# Telefon (ChatAssistant)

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
3. **Home Assistant:** *ChatAssistant → Konfigurieren → ☎️ Festnetz*:
   einschalten, Adresse `127.0.0.1` und dasselbe Geheimnis eintragen.
4. In der Karte erscheint der Reiter **Telefon**. Mit **Echo-Test** prüfst du
   Mikrofon und Ton, ohne die FRITZ!Box zu brauchen.

## Was passiert bei einem Anruf?
- Alle geöffneten Karten klingeln (außer bei „Nicht stören“; lautlose
  Stationen klingeln stumm). Wer zuerst annimmt, hat das Gespräch.
- Push aufs Handy mit **Öffnen** und **Ablehnen**, Ansage auf den Echo-Geräten
  und ein Eintrag im Anrufbuch. Verpasste Anrufe bekommen einen eigenen Push
  mit **Zurückrufen**.
- Im Gespräch: Stummschalten, Tastatur für Tonwahl (z. B. für Ansagemenüs)
  und Auflegen.

## Hinweise
- **Ports:** SIP 5070/UDP, WebSocket 8188, Manager 5038 und RTP 10000–10200
  hören nur auf `127.0.0.1`, solange `listen_lan` aus ist. Mit `listen_lan` an
  (nur nötig, wenn ChatAssistant auf einem anderen Rechner läuft) sind sie im
  LAN erreichbar. Gib sie nie ins Internet frei.
- **Unterwegs (seit v2.42.0):** Die Anmeldung läuft über Home Assistant und Karten nutzen automatisch konfigurierte TURN/ICE-Relais (`rtp_symmetric = yes`, `ice_support = yes`), sodass Festnetz-Anrufe auch unterwegs klappen (optional `external_ip` und `stun_server` in den App-Optionen).
- **Direkte SIP-Anbieter & Dual-Leitung (v2.42.0 / v2.44.0):** Unter `sip_provider` lassen sich statt `fritzbox` auch `sipgate`, `telekom`, `easybell`, `1und1` oder `custom` (`sip_registrar`, `sip_domain`, `sip_auth_user`, `outbound_proxy`) auswählen. Möchtest du **beide parallel** nutzen (z. B. Leitung 1 = `fritzbox` und Leitung 2 = `sipgate` im selben **Telefon**-Reiter), fülle zusätzlich `sip2_provider` + `sip2_username` + `sip2_password` aus; in der Karte erscheint automatisch die **Leitung**-Auswahl.
- Die Karten melden sich mit einem aus dem Geheimnis abgeleiteten Passwort an.
  Das Geheimnis selbst bleibt in der App und in ChatAssistant.
- `debug: true` schreibt ausführliche SIP-Protokolle ins Log der App.
