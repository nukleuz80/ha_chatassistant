#!/bin/sh
# Asterisk for ChatAssistant: IP phone on the FRITZ!Box, WebRTC towards the
# card (signalling tunnelled through Home Assistant), manager interface for
# the integration. Configuration is written from the app options on start.
set -e
on_error() {
  line="$1"
  code="$2"
  echo "[telefon] Startfehler in Zeile $line (Exit-Code $code). Bitte App-Log prüfen."
  exit "$code"
}
trap 'on_error "$LINENO" "$?"' ERR
OPTIONS=${OPTIONS:-/data/options.json}
opt() { jq -r ".$1 // empty" "$OPTIONS"; }

SIP_PROVIDER=$(opt sip_provider); SIP_PROVIDER=${SIP_PROVIDER:-fritzbox}
HOST=$(opt fritzbox_host); HOST=${HOST:-192.168.178.1}
SIP_USER=$(opt sip_username)
SIP_AUTH_USER=$(opt sip_auth_user); SIP_AUTH_USER=${SIP_AUTH_USER:-$SIP_USER}
SIP_PASS=$(opt sip_password)
SIP_REGISTRAR=$(opt sip_registrar)
SIP_DOMAIN=$(opt sip_domain)
SIP_REMOTE_PORT=$(opt sip_port); SIP_REMOTE_PORT=${SIP_REMOTE_PORT:-5060}
SIP_PROTO=$(opt sip_transport); SIP_PROTO=${SIP_PROTO:-udp}
OUTBOUND_PROXY=$(opt outbound_proxy)
SIP2_PROVIDER=$(opt sip2_provider); SIP2_PROVIDER=${SIP2_PROVIDER:-disabled}
SIP2_USER=$(opt sip2_username)
SIP2_AUTH_USER=$(opt sip2_auth_user); SIP2_AUTH_USER=${SIP2_AUTH_USER:-$SIP2_USER}
SIP2_PASS=$(opt sip2_password)
SIP2_REGISTRAR=$(opt sip2_registrar)
SIP2_DOMAIN=$(opt sip2_domain)
SIP2_REMOTE_PORT=$(opt sip2_port); SIP2_REMOTE_PORT=${SIP2_REMOTE_PORT:-5060}
SIP2_PROTO=$(opt sip2_transport); SIP2_PROTO=${SIP2_PROTO:-udp}
SIP2_OUTBOUND_PROXY=$(opt sip2_outbound_proxy)
STUN_SERVER=$(opt stun_server)
EXTERNAL_IP=$(opt external_ip)
SECRET=$(opt secret)
LISTEN_LAN=$(opt listen_lan)
DEBUG=$(opt debug)
ASSIST=$(opt assist_enabled)
ASSIST_PASS=$(opt assist_password)
# Never infer internal origin from a trunk, dialled number or SIP header.
# Only a separate, authenticated endpoint may enter the media context.
case "$ASSIST_PASS" in
  *[!a-zA-Z0-9_-]*|"") ASSIST=false ;;
esac
if [ "${#ASSIST_PASS}" -lt 20 ] || [ "$ASSIST_PASS" = "$SECRET" ] ||
   [ "$ASSIST_PASS" = "$SIP_PASS" ] || [ "$ASSIST_PASS" = "$SIP2_PASS" ] ||
   [ "$LISTEN_LAN" = true ] || [ "$DEBUG" = true ]; then
  ASSIST=false
fi
SIP_PORT=${SIP_PORT:-5070}
HTTP_PORT=${HTTP_PORT:-8188}
AMI_PORT=${AMI_PORT:-5038}

resolve_provider() {
  _prov="$1"; _reg="$2"; _dom="$3"; _pxy="$4"; _def_host="$5"
  case "$_prov" in
    sipgate)
      _reg=${_reg:-sipconnect.sipgate.de}
      _dom=${_dom:-sipgate.de}
      ;;
    telekom)
      _reg=${_reg:-tel.t-online.de}
      _dom=${_dom:-tel.t-online.de}
      _pxy=${_pxy:-sip:tel.t-online.de\;lr}
      ;;
    easybell)
      _reg=${_reg:-sip.easybell.de}
      _dom=${_dom:-sip.easybell.de}
      ;;
    1und1)
      _reg=${_reg:-sip.1und1.de}
      _dom=${_dom:-sip.1und1.de}
      ;;
    *)
      _reg=${_reg:-$_def_host}
      _dom=${_dom:-$_reg}
      ;;
  esac
  RESOLVED_REGISTRAR=$_reg
  RESOLVED_DOMAIN=$_dom
  RESOLVED_PROXY=$_pxy
}

resolve_provider "$SIP_PROVIDER" "$SIP_REGISTRAR" "$SIP_DOMAIN" "$OUTBOUND_PROXY" "$HOST"
SIP_REGISTRAR=$RESOLVED_REGISTRAR
SIP_DOMAIN=$RESOLVED_DOMAIN
OUTBOUND_PROXY=$RESOLVED_PROXY
if [ "$SIP2_PROVIDER" != "disabled" ]; then
  resolve_provider "$SIP2_PROVIDER" "$SIP2_REGISTRAR" "$SIP2_DOMAIN" "$SIP2_OUTBOUND_PROXY" "$SIP2_REGISTRAR"
  SIP2_REGISTRAR=$RESOLVED_REGISTRAR
  SIP2_DOMAIN=$RESOLVED_DOMAIN
  SIP2_OUTBOUND_PROXY=$RESOLVED_PROXY
fi

if [ ${#SECRET} -lt 16 ]; then
  echo "[telefon] Bitte in den App-Optionen ein secret mit mindestens 16 Zeichen setzen (dasselbe wie in ChatAssistant)."
  exit 1
fi
case "$SECRET$SIP_PASS$SIP_USER$SIP_AUTH_USER$SIP_REGISTRAR$SIP_DOMAIN$SIP2_PASS$SIP2_USER$SIP2_AUTH_USER$SIP2_REGISTRAR$SIP2_DOMAIN$EXTERNAL_IP$STUN_SERVER" in
  *[\;\"\'\\[:space:]]*) echo "[telefon] Optionen dürfen keine Leerzeichen, ; \" ' oder \\ enthalten."; exit 1 ;;
esac
# The cards log in with a password derived from the secret, so they never
# learn the manager secret itself (the integration derives it the same way)
SIP_PASSWORD=$(printf 'sip:%s' "$SECRET" | sha256sum | cut -c1-32)
BIND=127.0.0.1
[ "$LISTEN_LAN" = "true" ] && BIND=0.0.0.0

C=/etc/asterisk
mkdir -p $C /data/keys /var/log/asterisk /var/lib/asterisk /var/spool/asterisk /var/run/asterisk

cat > $C/asterisk.conf <<CONF
[directories]
astetcdir => /etc/asterisk
astmoddir => /usr/lib/asterisk/modules
astvarlibdir => /var/lib/asterisk
astdbdir => /data
astkeydir => /data
astdatadir => /var/lib/asterisk
astagidir => /var/lib/asterisk/agi-bin
astspooldir => /var/spool/asterisk
astrundir => /var/run/asterisk
astlogdir => /var/log/asterisk
[options]
verbose = 1
CONF

cat > $C/modules.conf <<CONF
[modules]
autoload = yes
CONF
# Modules this app does not use (they only log errors without their config)
for m in app_agent_pool app_alarmreceiver app_amd app_confbridge app_festival app_followme app_queue app_voicemail cdr_csv cdr_manager cdr_sqlite3_custom cel_manager cel_sqlite3_custom chan_console chan_sip pbx_ael pbx_dundi pbx_lua res_ari res_calendar res_hep res_http_media_cache res_parking res_phoneprov res_pjsip_notify res_stun_monitor res_config_sqlite3 res_statsd app_voicemail_imap app_minivm app_page app_adsiprog app_getcpeid res_adsi chan_iax2 chan_mgcp chan_skinny chan_unistim res_pjsip_phoneprov_provider cdr_custom cel_custom; do
  echo "noload = $m.so" >> $C/modules.conf
done
for f in /usr/lib/asterisk/modules/res_ari*.so /usr/lib/asterisk/modules/res_hep*.so; do
  [ -e "$f" ] && echo "noload = $(basename "$f")" >> $C/modules.conf
done
cat > $C/cdr.conf <<CONF
[general]
enable = no
CONF
cat > $C/indications.conf <<CONF
[general]
country = de
[de]
description = Germany
ringcadence = 1000,4000
dial = 425
busy = 425/480,0/480
ring = 425/1000,0/4000
congestion = 425/240,0/240
CONF
for f in cel.conf features.conf acl.conf udptl.conf ccss.conf pjsip_wizard.conf cli_aliases.conf pjproject.conf aeap.conf musiconhold.conf; do : > $C/$f; done

LEVELS="notice,warning,error"
[ "$DEBUG" = "true" ] && LEVELS="notice,warning,error,verbose(3)"
cat > $C/logger.conf <<CONF
[general]
[logfiles]
messages.log => $LEVELS
CONF

cat > $C/http.conf <<CONF
[general]
enabled = yes
bindaddr = $BIND
bindport = $HTTP_PORT
CONF

if [ "$ASSIST_PASS" = "$SIP_PASSWORD" ]; then
  ASSIST=false
fi
AMI_READ=call,system,user
AMI_TIMESTAMPS=no
if [ "$ASSIST" = true ]; then
  AMI_READ=call,system,user,dtmf
  AMI_TIMESTAMPS=yes
fi
cat > $C/manager.conf <<CONF
[general]
enabled = yes
timestampevents = $AMI_TIMESTAMPS
port = $AMI_PORT
bindaddr = $BIND

[chatassistant]
secret = $SECRET
read = $AMI_READ
; originate: chatassistant.phone_call. Asterisk cannot limit it to a context;
; the integration only originates into ca-call, and only this user with its
; random secret may send it. call and system were needed before.
write = call,system,originate
CONF
if [ "$ASSIST" = true ]; then
  # Asterisk 20.11 AudioSocket only relays voice. Forward non-DTMF events
  # as before, plus completed keys from the dedicated endpoint only.
  cat >> $C/manager.conf <<'CONF'
eventfilter(method(regex)) = ^Event: ([^D]|D[^T])
eventfilter(name(DTMFEnd),header(Channel),method(starts_with)) = PJSIP/caassist-
CONF
fi

cat > $C/rtp.conf <<CONF
[general]
rtpstart = 10000
rtpend = 10200
icesupport = yes
${STUN_SERVER:+stunaddr = $STUN_SERVER}
CONF

TRUNK_ID="fritzbox"
[ "$SIP_PROVIDER" != "fritzbox" ] && TRUNK_ID="siptrunk"
LINE1_ENABLED="no"
[ -n "$SIP_USER" ] && LINE1_ENABLED="yes"
LINE2_ENABLED="no"
[ "$SIP2_PROVIDER" != "disabled" ] && [ -n "$SIP2_USER" ] && [ -n "$SIP2_REGISTRAR" ] && LINE2_ENABLED="yes"

write_trunk() {
  _id="$1"; _auth="$2"; _prov="$3"; _ctx="$4"
  _user="$5"; _auser="$6"; _pass="$7"; _reg="$8"; _dom="$9"
  shift 9
  _rport="$1"; _proto="$2"; _proxy="$3"
  _tp="transport-udp"
  [ "$_proto" = "tcp" ] && _tp="transport-tcp"
  _psuf=""
  [ "$_rport" != "5060" ] && _psuf=":$_rport"
  cat <<CONF

; ---- SIP trunk $_id ($_prov) ----
[$_auth]
type = auth
auth_type = userpass
username = $_auser
password = $_pass

[$_id]
type = registration
transport = $_tp
outbound_auth = $_auth
server_uri = sip:$_reg$_psuf
client_uri = sip:$_user@$_dom
contact_user = $_user
${_proxy:+outbound_proxy = $_proxy}
retry_interval = 60
forbidden_retry_interval = 300
expiration = 300

[$_id]
type = aor
contact = sip:$_reg$_psuf
qualify_frequency = 30

[$_id]
type = endpoint
transport = $_tp
context = $_ctx
disallow = all
allow = alaw,ulaw,g722
outbound_auth = $_auth
aors = $_id
${_proxy:+outbound_proxy = $_proxy}
from_user = $_user
from_domain = $_dom
direct_media = no
dtmf_mode = rfc4733
rtp_symmetric = yes

[$_id]
type = identify
endpoint = $_id
match = $_reg
CONF
}

{
cat <<CONF
[global]
type = global
user_agent = ChatAssistant Telefon

[transport-udp]
type = transport
protocol = udp
bind = 0.0.0.0:$SIP_PORT
${EXTERNAL_IP:+external_media_address = $EXTERNAL_IP}
${EXTERNAL_IP:+external_signaling_address = $EXTERNAL_IP}

[transport-tcp]
type = transport
protocol = tcp
bind = 0.0.0.0:$SIP_PORT
${EXTERNAL_IP:+external_media_address = $EXTERNAL_IP}
${EXTERNAL_IP:+external_signaling_address = $EXTERNAL_IP}

[transport-ws]
type = transport
protocol = ws
bind = 0.0.0.0
${EXTERNAL_IP:+external_media_address = $EXTERNAL_IP}
${EXTERNAL_IP:+external_signaling_address = $EXTERNAL_IP}

; ---- the cards (all of them share one account, each is a contact) ----
[ca]
type = auth
auth_type = userpass
username = ca
password = $SIP_PASSWORD

[ca]
type = aor
max_contacts = 5
remove_existing = yes
remove_unavailable = yes
qualify_frequency = 0

[ca]
type = endpoint
transport = transport-ws
webrtc = yes
ice_support = yes
rtp_symmetric = yes
force_rport = yes
rewrite_contact = yes
context = from-ca
disallow = all
allow = alaw,ulaw,opus
auth = ca
aors = ca
dtls_auto_generate_cert = yes
CONF
if [ "$LINE1_ENABLED" = "yes" ]; then
  write_trunk "$TRUNK_ID" "trunk-auth" "$SIP_PROVIDER" "from-line1" \
    "$SIP_USER" "$SIP_AUTH_USER" "$SIP_PASS" "$SIP_REGISTRAR" "$SIP_DOMAIN" \
    "$SIP_REMOTE_PORT" "$SIP_PROTO" "$OUTBOUND_PROXY"
fi
if [ "$LINE2_ENABLED" = "yes" ]; then
  write_trunk "siptrunk2" "trunk2-auth" "$SIP2_PROVIDER" "from-line2" \
    "$SIP2_USER" "$SIP2_AUTH_USER" "$SIP2_PASS" "$SIP2_REGISTRAR" "$SIP2_DOMAIN" \
    "$SIP2_REMOTE_PORT" "$SIP2_PROTO" "$SIP2_OUTBOUND_PROXY"
fi
if [ "$ASSIST" = true ]; then
  cat <<CONF

[caassist]
type = auth
auth_type = userpass
username = caassist
password = $ASSIST_PASS

[caassist]
type = aor
max_contacts = 1
remove_existing = yes

[caassist]
type = endpoint
transport = transport-udp
auth = caassist
aors = caassist
context = ca-assist
dtmf_mode = rfc4733
deny = 0.0.0.0/0
permit = 10.0.0.0/8
permit = 172.16.0.0/12
permit = 192.168.0.0/16
direct_media = no
allow_transfer = no
disallow = all
allow = alaw,ulaw
CONF
fi
} > $C/pjsip.conf

DEFAULT_TRUNK="$TRUNK_ID"
TRUNK1_TARGET="$TRUNK_ID"
[ "$LINE1_ENABLED" = "no" ] && [ "$LINE2_ENABLED" = "yes" ] && DEFAULT_TRUNK="siptrunk2" && TRUNK1_TARGET="siptrunk2"
TRUNK2_TARGET="siptrunk2"
[ "$LINE2_ENABLED" = "no" ] && TRUNK2_TARGET="$DEFAULT_TRUNK"

cat > $C/extensions.conf <<'CONF'
[general]
static = yes
writeprotect = yes

[add-line]
exten => s,1,ExecIf($["${CA_LINE}" != ""]?Set(PJSIP_HEADER(add,X-CA-Line)=${CA_LINE}))
 same => n,Return()

[from-line1]
exten => _[0-9a-zA-Z+*#].,1,Set(__CA_LINE=__TRUNK_ID__)
 same => n,Goto(from-fritz,${EXTEN},1)
exten => s,1,Set(__CA_LINE=__TRUNK_ID__)
 same => n,Goto(from-fritz,ring,1)

[from-line2]
exten => _[0-9a-zA-Z+*#].,1,Set(__CA_LINE=siptrunk2)
 same => n,Goto(from-fritz,${EXTEN},1)
exten => s,1,Set(__CA_LINE=siptrunk2)
 same => n,Goto(from-fritz,ring,1)

; Incoming from FRITZ!Box or SIP line: ring every card. While no card is open
; the caller hears ringing; a card opened from the push joins within 45 s.
[from-fritz]
exten => _[0-9a-zA-Z+*#].,1,Goto(ring,1)
exten => s,1,Goto(ring,1)
exten => ring,1,Set(CA_GUARD=)
 same => n,UserEvent(CAIncoming,Number: ${CALLERID(num)},Name: ${CALLERID(name)},Line: ${CA_LINE})
 same => n,Ringing()
 same => n,Set(TRIES=0)
 same => n,GotoIf($["${DB(ca/guard)}" != "1"]?look)
; Phone doorman switched on: the integration says within half a second
; whether it may take this call later, and after how many seconds.
 same => n(ask),Wait(0.1)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($["${CA_GUARD}" = "" & ${TRIES} < 5]?ask)
 same => n,Set(CA_START=${EPOCH})
 same => n,GotoIf($[0${CA_GUARD} > 0]?ca-guard,wait,1)
 same => n(plain),Set(TRIES=0)
 same => n(look),Set(DIALS=${PJSIP_DIAL_CONTACTS(ca)})
 same => n,GotoIf($["${DIALS}" != ""]?dial)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($[${TRIES} > 22]?gone)
 same => n,Wait(2)
 same => n,Goto(look)
 same => n(dial),Dial(${DIALS},60,b(add-line^s^1))
 same => n(gone),Hangup()

; Phone doorman: ring as usual, then hand an unanswered call to the integration.
; Dial() decides about the time, so an answered call can never be taken away.
[ca-guard]
exten => wait,1,Set(LEFT=$[${CA_GUARD} - ${EPOCH} + ${CA_START}])
 same => n,GotoIf($[${LEFT} < 1]?take,1)
 same => n,Set(DIALS=${PJSIP_DIAL_CONTACTS(ca)})
 same => n,GotoIf($["${DIALS}" = ""]?later)
 same => n,Dial(${DIALS},${LEFT},b(add-line^s^1))
 same => n,GotoIf($["${DIALSTATUS}" = "CHANUNAVAIL"]?later)
 same => n,GotoIf($[${CA_GUARD} - ${EPOCH} + ${CA_START} < 2]?take,1)
 same => n,Hangup()
 same => n(later),Ringing()
 same => n,Wait(1)
 same => n,Goto(wait,1)
; Without an answer from the integration, or with "-", it simply rings on.
exten => take,1,Set(CA_MEDIA=)
 same => n,Ringing()
 same => n,UserEvent(CAGuard)
 same => n,Set(TRIES=0)
 same => n(media),Wait(0.1)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($["${CA_MEDIA}" = "" & ${TRIES} < 100]?media)
 same => n,GotoIf($["${CA_MEDIA}" = "" | "${CA_MEDIA}" = "-"]?from-fritz,ring,plain)
 same => n,Set(TIMEOUT(absolute)=150)
 same => n,Answer()
 same => n,AudioSocket(${CA_MEDIA})
 same => n,Hangup()

; From the cards: *43 is the echo test; outgoing calls honor optional X-CA-Line header
[from-ca]
exten => *43,1,UserEvent(CAOutgoing,Number: *43,Line: echo)
 same => n,Answer()
 same => n,Echo()
 same => n,Hangup()
exten => _[0-9+*#].,1,Set(REQ_LINE=${PJSIP_HEADER(read,X-CA-Line)})
 same => n,Set(DIAL_TRUNK=__DEFAULT_TRUNK__)
 same => n,ExecIf($["${REQ_LINE}" = "line2" || "${REQ_LINE}" = "siptrunk2"]?Set(DIAL_TRUNK=__TRUNK2_TARGET__))
 same => n,ExecIf($["${REQ_LINE}" = "line1" || "${REQ_LINE}" = "fritzbox" || "${REQ_LINE}" = "siptrunk"]?Set(DIAL_TRUNK=__TRUNK1_TARGET__))
 same => n,UserEvent(CAOutgoing,Number: ${EXTEN},Line: ${DIAL_TRUNK})
 same => n,Dial(PJSIP/${EXTEN}@${DIAL_TRUNK},120)
 same => n,Hangup()

; Automated calls (chatassistant.phone_call): Asterisk dials, and once the
; callee answers, the integration speaks over AudioSocket. AudioSocket always
; ends with a hangup (app_audiosocket.c returns -1), so nothing runs after it.
[ca-call]
exten => up,1,Set(TIMEOUT(absolute)=300)
 same => n,UserEvent(CACall)
 same => n,Set(TRIES=0)
 same => n(wait),Wait(0.1)
 same => n,GotoIf($["${CA_MEDIA}" != ""]?ready)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($[${TRIES} < 100]?wait)
 same => n,Hangup()
 same => n(ready),AudioSocket(${CA_MEDIA})
 same => n,Hangup()
CONF

if [ "$ASSIST" = true ]; then
  cat >> $C/extensions.conf <<'CONF'

[ca-assist]
exten => *44,1,Set(TIMEOUT(absolute)=35)
 same => n,Set(CA_MEDIA=)
 same => n,UserEvent(CAAssist)
 same => n,Set(TRIES=0)
 same => n(wait),Wait(0.1)
 same => n,GotoIf($["${CA_MEDIA}" != ""]?ready)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($[${TRIES} < 30]?wait)
 same => n,Hangup()
 same => n(ready),Answer()
 same => n,AudioSocket(${CA_MEDIA})
 same => n,Hangup()
CONF
fi

sed -i -e "s/__TRUNK_ID__/$TRUNK_ID/g" -e "s/__DEFAULT_TRUNK__/$DEFAULT_TRUNK/g" -e "s/__TRUNK1_TARGET__/$TRUNK1_TARGET/g" -e "s/__TRUNK2_TARGET__/$TRUNK2_TARGET/g" $C/extensions.conf
[ "$LINE1_ENABLED" = "no" ] && [ "$LINE2_ENABLED" = "no" ] && [ "$ASSIST" != true ] && echo "[telefon] Kein SIP-/FRITZ!Box-Benutzer gesetzt: nur der Echo-Test (*43) geht."
echo "[telefon] Asterisk startet (Leitung 1: $SIP_PROVIDER/$LINE1_ENABLED -> $SIP_REGISTRAR, Leitung 2: $SIP2_PROVIDER/$LINE2_ENABLED -> $SIP2_REGISTRAR, Manager $BIND:$AMI_PORT, WebSocket $BIND:$HTTP_PORT/ws)"
: > /var/log/asterisk/messages.log
asterisk -f &
PID=$!
tail -F /var/log/asterisk/messages.log &
wait $PID
