# Telefon (ChatAssistant)

🇬🇧 [English version](#english)

Bringt das Festnetz der FRITZ!Box in die ChatAssistant-Karte. Die App ist ein
schlankes [Asterisk](https://www.asterisk.org): Sie meldet sich als IP-Telefon
an der FRITZ!Box an. Die Karten melden sich bei der App an (über Home Assistant,
also auch per HTTPS und Nabu Casa) und klingeln bei Anrufen. Aus dem Reiter
**Telefon** rufst du selbst an.

## Einrichtung
1. **FRITZ!Box:** *Telefonie → Telefoniegeräte → Neues Gerät einrichten →
   Telefon (mit und ohne Anrufbeantworter) → LAN/WLAN (IP-Telefon)*. Namen
   vergeben, **Benutzername** und **Kennwort** festlegen und die Rufnummern
   wählen, auf die das Gerät reagieren soll.
2. **App-Optionen:**
   - `fritzbox_host`: **empfohlen direkt die IP-Adresse** (z. B. `192.168.178.1`), da `fritz.box` in Docker-/Container-Umgebungen oft nicht aufgelöst wird.
   - `sip_username` / `sip_password`: aus Schritt 1
   - `secret`: ein zufälliges Geheimnis mit mindestens 16 Zeichen (keine
     Leerzeichen und keine Anführungszeichen). Dasselbe kommt gleich in
     ChatAssistant.
   App starten.
3. **Home Assistant:** *ChatAssistant → Konfigurieren → 📞 Telefon*:
   **Festnetz verwenden** einschalten, Adresse `127.0.0.1` und dasselbe Geheimnis eintragen.
4. In der Karte erscheint der Reiter **Telefon**. Mit **Echo-Test** prüfst du
   Mikrofon und Ton, ohne die FRITZ!Box zu brauchen.

## Was passiert bei einem Anruf?
- Alle geöffneten Karten klingeln (außer bei „Nicht stören“; lautlose
  Stationen klingeln stumm). Wer zuerst annimmt, hat das Gespräch.
- Push aufs Handy mit **Öffnen** und **Ablehnen**, Ansage auf den Echo-Geräten
  und ein Eintrag im Anrufbuch. Verpasste Anrufe bekommen einen eigenen Push
  mit **Zurückrufen**.
- Mit dem **Telefon-Türsteher** (Optionen von ChatAssistant, ab Werk aus) nimmt
  ein Assistent Anrufe an, die niemand annimmt. Bekannte Nummern klingeln nur.
- Im Gespräch: Stummschalten, Tastatur für Tonwahl (z. B. für Ansagemenüs)
  und Auflegen.

## Hinweise
- **Ports:** SIP 5070/UDP, WebSocket 8188, Manager 5038 und RTP 10000–10200
  hören nur auf `127.0.0.1`, solange `listen_lan` aus ist. Mit `listen_lan` an
  (nur nötig, wenn ChatAssistant auf einem anderen Rechner läuft) sind sie im
  LAN erreichbar. Gib sie nie ins Internet frei.
- **Unterwegs:** Die Anmeldung läuft über Home Assistant und Karten nutzen automatisch konfigurierte TURN/ICE-Relais (`rtp_symmetric = yes`, `ice_support = yes`), sodass Festnetz-Anrufe auch unterwegs klappen (optional `external_ip` und `stun_server` in den App-Optionen).
- **Direkte SIP-Anbieter & Dual-Leitung:** Unter `sip_provider` lassen sich statt `fritzbox` auch `sipgate`, `telekom`, `easybell`, `1und1` oder `custom` (`sip_registrar`, `sip_domain`, `sip_auth_user`, `outbound_proxy`) auswählen. Möchtest du **beide parallel** nutzen (z. B. Leitung 1 = `fritzbox` und Leitung 2 = `sipgate` im selben **Telefon**-Reiter), fülle zusätzlich `sip2_provider` + `sip2_username` + `sip2_password` aus; in der Karte erscheint automatisch die **Leitung**-Auswahl.
- Die Karten melden sich mit einem aus dem Geheimnis abgeleiteten Passwort an.
  Das Geheimnis selbst bleibt in der App und in ChatAssistant.
- `debug: true` schreibt ausführliche SIP-Protokolle ins Log der App.

## English

Brings the FRITZ!Box landline to the ChatAssistant card. The app is a lean
[Asterisk](https://www.asterisk.org): it registers with the FRITZ!Box as an IP
phone. The cards connect to the app (through Home Assistant, so also over HTTPS
and Nabu Casa) and ring when a call comes in. Make calls from the **Phone** tab.

### Setup
1. **FRITZ!Box:** Go to *Telefonie → Telefoniegeräte → Neues Gerät einrichten →
   Telefon (mit und ohne Anrufbeantworter) → LAN/WLAN (IP-Telefon)*. Give it a
   name, set a **user name** and **password** and choose the numbers the device
   should respond to.
2. **App options:**
   - `fritzbox_host`: **the IP address is recommended** (e.g. `192.168.178.1`), because `fritz.box` often cannot be resolved in Docker and container environments.
   - `sip_username` / `sip_password`: from step 1
   - `secret`: a random secret with at least 16 characters (no spaces and no
     quotation marks). You will enter the same one in ChatAssistant.
   Start the app.
3. **Home Assistant:** Go to *ChatAssistant → Configure → 📞 Phone*, turn on
   **Use the landline** and enter the address `127.0.0.1` and the same secret.
4. The **Phone** tab appears in the card. Use the echo test to check your
   microphone and sound without needing the FRITZ!Box.

### What happens during a call?
- All open cards ring (except with "Do not disturb"; silent stations ring
  without sound). Whoever answers first takes the call.
- Phones get a push with buttons to open or decline, Echo devices can announce the
  call, and it is added to the call log. Missed calls get their own push with a
  button to call back.
- With the **phone doorman** (ChatAssistant options, off by default), an
  assistant takes calls nobody answers. Known numbers just ring.
- During the call: mute, keypad for touch tones (e.g. for phone menus) and hang up.

### Notes
- **Ports:** SIP 5070/UDP, WebSocket 8188, Manager 5038 and RTP 10000–10200
  listen only on `127.0.0.1` while `listen_lan` is off. With `listen_lan` on
  (only needed if ChatAssistant runs on another machine), they can be reached
  on the LAN. Never expose them to the internet.
- **Away from home:** Sign-in goes through Home Assistant and cards automatically use the configured TURN/ICE relays (`rtp_symmetric = yes`, `ice_support = yes`), so landline calls also work on the go (optionally set `external_ip` and `stun_server` in the app options).
- **Direct SIP providers and two lines:** Under `sip_provider` you can select `sipgate`, `telekom`, `easybell`, `1und1` or `custom` (`sip_registrar`, `sip_domain`, `sip_auth_user`, `outbound_proxy`) instead of `fritzbox`. To use **both at the same time** (e.g. line 1 = `fritzbox` and line 2 = `sipgate` in the same **Phone** tab), also fill in `sip2_provider` + `sip2_username` + `sip2_password`. The card then shows a line selector.
- The cards sign in with a password derived from the secret.
  The secret itself stays in the app and in ChatAssistant.
- `debug: true` writes detailed SIP logs to the app log.
