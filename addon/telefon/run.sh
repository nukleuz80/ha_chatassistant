#!/bin/sh
# Asterisk for ChatAssistant: IP phone on the FRITZ!Box, WebRTC towards the
# card (signalling tunnelled through Home Assistant), manager interface for
# the integration. Configuration is written from the app options on start.
set -e
OPTIONS=${OPTIONS:-/data/options.json}
opt() { jq -r ".$1 // empty" "$OPTIONS"; }

HOST=$(opt fritzbox_host); HOST=${HOST:-fritz.box}
SIP_USER=$(opt sip_username)
SIP_PASS=$(opt sip_password)
SECRET=$(opt secret)
LISTEN_LAN=$(opt listen_lan)
DEBUG=$(opt debug)
SIP_PORT=${SIP_PORT:-5070}
HTTP_PORT=${HTTP_PORT:-8188}
AMI_PORT=${AMI_PORT:-5038}

if [ ${#SECRET} -lt 16 ]; then
  echo "[telefon] Bitte in den App-Optionen ein secret mit mindestens 16 Zeichen setzen (dasselbe wie in ChatAssistant)."
  exit 1
fi
case "$SECRET$SIP_PASS$SIP_USER$HOST" in
  *[\;\"\'\\[:space:]]*) echo "[telefon] secret, Benutzername, Kennwort und Adresse dürfen keine Leerzeichen, ; \" ' oder \\ enthalten."; exit 1 ;;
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

cat > $C/manager.conf <<CONF
[general]
enabled = yes
port = $AMI_PORT
bindaddr = $BIND

[chatassistant]
secret = $SECRET
read = call,system,user
write = call,system
CONF

cat > $C/rtp.conf <<CONF
[general]
rtpstart = 10000
rtpend = 10200
icesupport = yes
stunaddr = stun.l.google.com:19302
CONF

{
cat <<CONF
[global]
type = global
user_agent = ChatAssistant Telefon

[transport-udp]
type = transport
protocol = udp
bind = 0.0.0.0:$SIP_PORT

[transport-ws]
type = transport
protocol = ws
bind = 0.0.0.0

; ---- the cards (all of them share one account, each is a contact) ----
[ca]
type = auth
auth_type = userpass
username = ca
password = $SIP_PASSWORD

[ca]
type = aor
max_contacts = 20
remove_existing = no
qualify_frequency = 0

[ca]
type = endpoint
transport = transport-ws
webrtc = yes
context = from-ca
disallow = all
allow = alaw,ulaw
auth = ca
aors = ca
dtls_auto_generate_cert = yes
CONF
if [ -n "$SIP_USER" ]; then
cat <<CONF

; ---- the FRITZ!Box: this app is an IP phone there ----
[fritzbox-auth]
type = auth
auth_type = userpass
username = $SIP_USER
password = $SIP_PASS

[fritzbox]
type = registration
transport = transport-udp
outbound_auth = fritzbox-auth
server_uri = sip:$HOST
client_uri = sip:$SIP_USER@$HOST
contact_user = $SIP_USER
retry_interval = 60
forbidden_retry_interval = 300
expiration = 300

[fritzbox]
type = aor
contact = sip:$HOST
qualify_frequency = 30

[fritzbox]
type = endpoint
transport = transport-udp
context = from-fritz
disallow = all
allow = alaw,ulaw,g722
outbound_auth = fritzbox-auth
aors = fritzbox
from_user = $SIP_USER
from_domain = $HOST
direct_media = no
dtmf_mode = rfc4733
rtp_symmetric = yes

[fritzbox]
type = identify
endpoint = fritzbox
match = $HOST
CONF
fi
} > $C/pjsip.conf

cat > $C/extensions.conf <<'CONF'
[general]
static = yes
writeprotect = yes

; Incoming from the FRITZ!Box: ring every card. While no card is open the
; caller hears ringing; a card opened from the push joins within 45 s.
[from-fritz]
exten => _[0-9a-zA-Z+*#].,1,Goto(ring,1)
exten => s,1,Goto(ring,1)
exten => ring,1,UserEvent(CAIncoming,Number: ${CALLERID(num)},Name: ${CALLERID(name)})
 same => n,Ringing()
 same => n,Set(TRIES=0)
 same => n(look),Set(DIALS=${PJSIP_DIAL_CONTACTS(ca)})
 same => n,GotoIf($["${DIALS}" != ""]?dial)
 same => n,Set(TRIES=$[${TRIES} + 1])
 same => n,GotoIf($[${TRIES} > 22]?gone)
 same => n,Wait(2)
 same => n,Goto(look)
 same => n(dial),Dial(${DIALS},60)
 same => n(gone),Hangup()

; From the cards: *43 is the echo test, everything else goes to the FRITZ!Box
[from-ca]
exten => *43,1,UserEvent(CAOutgoing,Number: *43)
 same => n,Answer()
 same => n,Echo()
 same => n,Hangup()
exten => _[0-9+*#].,1,UserEvent(CAOutgoing,Number: ${EXTEN})
 same => n,Dial(PJSIP/${EXTEN}@fritzbox,120)
 same => n,Hangup()
CONF

[ -z "$SIP_USER" ] && echo "[telefon] Kein FRITZ!Box-Benutzer gesetzt: nur der Echo-Test (*43) geht."
echo "[telefon] Asterisk startet (FRITZ!Box $HOST, Manager $BIND:$AMI_PORT, WebSocket $BIND:$HTTP_PORT/ws, SIP UDP $SIP_PORT)"
: > /var/log/asterisk/messages.log
asterisk -f &
PID=$!
tail -F /var/log/asterisk/messages.log &
wait $PID
