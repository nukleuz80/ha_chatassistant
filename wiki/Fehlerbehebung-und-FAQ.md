🏠 [Start](Home) · 🇬🇧 [English version](Troubleshooting-and-FAQ)

## Was kann ich mit ChatAssistant machen?

ChatAssistant ist eine Video- und Sprach-Gegensprechanlage, Türklingelzentrale und Messenger für Home Assistant. Im Dashboard kannst du anrufen und chatten, sehen, wer vor der Tür steht, und Festnetz, Messenger-Konten oder eine Xplora-Uhr einbinden.

- **[Gegensprechanlage & Direktchat](Lokale-Gegensprechanlage-und-Hauskonferenz)**. Sprach- und Videoanrufe, Rundruf, Hauskonferenzen mit Gästen und Tonsteuerung pro Teilnehmer. Verschlüsselter Direktchat mit Text, Medien, Sprachnachrichten, Reaktionen, Antworten, Anheften, Bearbeiten, Löschen, Weiterleiten und Merken in Brainstorm oder Aufgabenlisten.
- **[Dashboard & Anrufsteuerung](Dashboard-Karten-und-Bedienung)**. Seitenleiste oder Dashboard-Karte als Kachel, Detailansicht oder Kiosk, schwebendes Anruffenster, 🧪 Bildschirmfreigabe im Desktop-Browser, Ton- und Kamerasteuerung, Live-Gesichtseffekte und eigene Klingeltöne.
- **[Türklingel & Kameras](Türklingel)**. Türklingel für jede Kamera, 🧪 QR-Klingel für Besucher ohne App, Livebilder und Kamera-Reiter, Einblendung beim Klingeln, Besucherfotos, 🧪 Türassistent, Türöffner, Schnellantworten und Handy-Benachrichtigungen.
- **[Babyphone](Babyphone)** 🧪. Tablet, Handy oder Kamera hört im Kinderzimmer zu und alarmiert dich, mit Bildschirmschoner, Einschlafmusik, Gegensprechen, Nachtlicht und Raumklima.
- **[Freunde & Raum-Codes](Freunde-und-Remote-Verbindungen)**. Anrufe und Chats zwischen Home-Assistant-Installationen, PIN-geschützte Freundeseinladungen, Raum-Codes mit QR-Einladung und optionaler TURN-Relay.
- **[Festnetz & SIP](Festnetz-ueber-die-FRITZBox)**. Ein- und ausgehende Anrufe über FRITZ!Box oder einen SIP-Anbieter, Telefonbuchabgleich per FRITZ!Box oder CardDAV, Kontaktauswahl in unterstützten Handy-Browsern, Leitungswahl, Halten, Weitervermitteln und 🧪 Telefon-Türsteher für unbeantwortete Anrufe.
- **[Messenger-Konten](Messenger-Module)**. Telegram, WhatsApp (WAHA), Signal, 🧪 Discord und Matrix. Anhänge, Sprachnachrichten, Suche, Mediengalerie, optionales lokales Archiv, WhatsApp-Verlaufsimport, geplante Nachrichten, Vorlesen, Status und Stories sowie Hinweise auf Messenger-Anrufe.
- **[Messenger-Unterhaltungen](Messenger-Module)**. Antworten, Reaktionen, Bearbeiten, Löschen, Weiterleiten, Lesebestätigungen, Tipp- und Online-Status, @Erwähnungen, Standorte senden und anzeigen, Entwürfe pro Chat, Chatlisten-Filter, Emoji-Auswahl und Sternmarkierungen. Die Verfügbarkeit hängt vom Dienst und Chat ab.
- **[Xplora-Uhr](Xplora-Uhr)**. Chat mit Medien und Sprachnachrichten, geräteübergreifende Kurztexte im Home-Assistant-Profil, Uhrenfreigaben, Anrufe, Messwerte, Standortverlauf, Uhrensteuerung, Schulzeiten und Erinnerungen.
- **[Untertitel, Protokolle & KI](Transkription-Protokolle-und-KI)**. Live-Untertitel, Transkription von Sprachnachrichten und Festnetzgesprächen, durchsuchbare Gesprächsprotokolle mit Export, KI-Zusammenfassungen und -Auswertung, KI-Antwortvorschläge und Übersetzungen im Direktchat, Brainstorm-Vorschläge und Wochenrückblick.
- **[Anrufbuch, Statistik & Benachrichtigungen](Anrufbuch-Statistik-und-Push)**. Anrufverlauf, Anruf- und Messenger-Statistik, Push mit Aktionsschaltflächen, Echo-Ansagen, Präsenz, einzelne Kontakte oder Chats stummschalten, Ruhezeiten, Lautlos und Nicht stören.
- **[Automationen](Automationen-und-Beispiele) · [Datenschutz und Diagnose](Datenschutz-und-DSGVO)**. Automationsvorlagen und -aktionen, Ereignisse und Sensoren für eigene Automationen, Speicherdauer, Export eigener Daten und Diagnose-Downloads.

**Wo sehe ich Linkvorschauen?** In [Messenger-Chats](Messenger-Module#lokale-linkvorschau) zeigt die Karte beim Schreiben und beim Lesen eine Vorschau zum ersten öffentlichen Link.

**Funktionswünsche sind ausdrücklich willkommen!** Fehlt dir etwas in ChatAssistant? [Eröffne ein neues Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) und erzähl uns, was dir helfen würde.

**🧪 Experimentell** · Diese Funktionen liefen in Tests, sind aber auf echten Geräten noch nicht breit erprobt. Dazu gehören Babyphone, Türassistent, QR-Klingel, Telefon-Türsteher, Familiengruppe und Live-Übersetzung, die Bildschirmfreigabe mit und ohne Ton (auch mit Freunden), die Echo-Lautstärke nach Uhrzeit samt Ausnahmen, passive Stationen und die Erreichbarkeit auf allen HA-Seiten sowie das Discord-Modul.

**Wie läuft es bei dir?** [Berichte in einem neuen Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new), was klappt und wo es hakt. Nenne bitte dein Gerät und den Browser oder die App. Besonders helfen uns Erfahrungen mit experimentellen Funktionen.

## Unterstützte Geräte und bekannte Grenzen

| Gerät oder Dienst | Voraussetzungen und Grenzen |
| --- | --- |
| Browser und HA-App | Für Hausanrufe brauchst du WebRTC, HTTPS und Mikrofonzugriff, für Video zusätzlich eine Kamera. Bei CGNAT oder strengen Firewalls kann ein TURN-Relay nötig sein. Die [Gerätetabelle zur 🧪 Bildschirmfreigabe](Lokale-Gegensprechanlage-und-Hauskonferenz#bildschirmfreigabe) zeigt, wer Bild und Ton teilen kann. |
| [Türklingel](Türklingel) | Klingeln kann eine Taste als `event.*`, `binary_sensor.*`, `button.*` oder `input_button.*` oder der [Knopf in der Karte](Türklingel#klingelknopf-in-der-karte). Für das Livebild brauchst du eine HA-Kamera. Sprechen über die Klingel geht nur mit Eufy. Eufy T8200 unterstützt den P2P-Start. Bei anderen Modellen wie Reolink prüfe zuerst, welche Entitäten die HA-Integration bereitstellt. |
| [FRITZ!Box oder SIP-Anbieter](Festnetz-ueber-die-FRITZBox) | Für Festnetzgespräche benötigt die Karte die Telefon-App mit Asterisk und eine registrierte SIP-Leitung. |
| [Xplora-Uhr](Xplora-Uhr) | Erfordert HA Xplora Watch. Akku- und Ladesensoren setzen ein Konto mit Erziehungsberechtigung voraus. |
| [Echo](Anrufbuch-Statistik-und-Push) | Ansagen erfordern Alexa Media Player. Die 🧪 zeitgesteuerte Lautstärke samt Ausnahmen ist experimentell. |
| [Messenger](Messenger-Module#die-fünf-messenger-module) | WhatsApp benötigt WAHA, Signal die signal-cli REST API. Matrix ist mit unverschlüsselten Räumen getestet. Für verschlüsselte Räume verwende deinen Matrix-Client. 🧪 Discord benötigt einen Bot. |

## Meine Station ist sichtbar, klingelt aber nicht

<details>
<summary>Die Station erscheint in der Liste, nimmt aber keine Anrufe an</summary>

Eine 🧪 passive Station kann sichtbar sein, ohne Anrufe zu empfangen. Öffne die ChatAssistant-Karte auf dem Zielgerät, schalte **Nicht stören** aus und rufe die Station über **Chat** erneut an.

</details>

<details>
<summary>Der Anruf erscheint ohne Klingelton</summary>

Prüfe den Lautlos-Schalter der Station und die Lautstärke des Geräts. Wenn der Schalter abends von selbst wieder angeht, prüfe die Automationen für `chatassistant.set_quiet`.

</details>

## Warum bietet der Marketplace eine ältere Version an?

Standardmäßig lädt der Marketplace die neueste stabile Version. Für einen Vorabstand öffne dort ChatAssistant und wähle **⋮ → Neu herunterladen → Beta-Versionen anzeigen**. Wähle die Version und starte Home Assistant neu. Bei manueller Installation öffne das gewünschte Release und verwende dessen `chatassistant.zip`. [GitHub-Releases](https://github.com/nukleuz80/ha_chatassistant/releases)

## Kamera oder Mikrofon wird nicht erkannt / blockiert

* **Ursache:** Moderne Browser blockieren Kamera- und Mikrofonzugriffe auf unverschlüsselten `http://`-Seiten.
* **Lösung:** Rufe Home Assistant über **HTTPS** (z. B. Nabu Casa, Reverse Proxy, Tailscale Serve/Funnel) oder `http://localhost` auf. Ohne HTTPS schaltet ChatAssistant automatisch in den Zuhören-Modus (`recvonly`).
* Prüfe unter **⚙️ Einstellungen → Anrufe & Ton → Mikrofon & Ton**, ob das gewünschte Gerät gewählt ist und der 4-Sekunden-Test funktioniert.

## Muss ich Ports im Router öffnen?

Lokale Anrufe brauchen keine Änderung am Router. Raum-Codes nutzen einen öffentlichen Broker. Für Freunde braucht ihr einen erreichbaren HTTPS-Weg zwischen den Haushalten, zum Beispiel Home Assistant Cloud oder einen passenden Tunnel. Die internen Ports der Telefon-App bleiben im lokalen Netz.

## Keine Bild-/Tonverbindung bei Freunden oder über Mobilfunk (CGNAT / Firewall)

* Wenn zwei Netze hinter striktem symmetrischem NAT liegen, blockieren Firewalls direkte UDP-Pakete.
* **Abhilfe:** Hinterlege unter *Konfigurieren → 🌍 Freunde & Fernzugriff → TURN-Server & schwierige Netze* einen eigenen `coturn` **TURN-Server** (empfohlen mit `turn_secret` / `use-auth-secret`) und aktiviere bei einseitigem CGNAT **Asymmetrische Signalisierung**.

## Festnetz: Reiter „Telefon“ zeigt „Verbindet …“ oder Telefonbuch lädt nicht

* **App läuft nicht / falsches Geheimnis:** Prüfe `binary_sensor.chatassistant_hub_festnetz_verbunden` und dessen Attribute (`app_connected`, `registered`, `error`). Das `secret` in den Add-on-Optionen muss exakt mit dem in *ChatAssistant → Konfigurieren → 📞 Telefon* übereinstimmen (mind. 16 Zeichen).
* **Telefonbuch-Fehler (`phonebook_error`):**
  * In der FRITZ!Box muss **TR-064** aktiv sein (*Heimnetz → Netzwerk → Netzwerkeinstellungen → Zugriff für Anwendungen zulassen*).
  * Der FRITZ!Box-Benutzer benötigt mindestens das Recht *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste* (oder *FRITZ!Box Einstellungen*).
* **Unterwegs:** Wenn das Telefon registriert ist, aber der Ton fehlt, prüfe die TURN-/ICE-Einstellungen und teste im Heim-WLAN, um das Verbindungsproblem einzugrenzen.

## Live-Untertitel erscheinen nicht oder Firefox streikt

* **Firefox:** Unterstützt die Browser Web Speech API (`browser`) nicht. Richte in Home Assistant eine STT-Integration ein (z. B. Whisper oder Home Assistant Cloud) und stelle den Modus auf `auto` oder `ha`.
* **Zustimmung:** Im Gespräch wird erst transkribiert, wenn die jeweilige Seite dem **Mitschreiben (Untertitel)** zugestimmt hat.

## Kann WhatsApp oder Signal meine Nummer sperren oder abmelden?

* **Signal:** Mit **Mit Handy koppeln** passiert deinem Konto nichts; das Handy bleibt Hauptgerät. **Neue Nummer registrieren** mit einer Nummer, die schon auf deinem Handy läuft, meldet das Handy ab. Dafür nur eine Zweitnummer nehmen.
* **WhatsApp:** Die Kopplung ist ein verknüpftes Gerät wie WhatsApp Web. WAHA ist aber inoffiziell, daher kann WhatsApp das Konto sperren (selten, oft zeitweise, Einspruch möglich). Die Rufnummer bleibt nutzbar. Am sichersten testest du mit einer Zweitnummer. Details: [Messenger-Module](Messenger-Module#whatsapp-einrichten).
* Trennen geht jederzeit am Handy unter *Verknüpfte Geräte* bzw. *Gekoppelte Geräte*.

## Discord: Nachrichten kommen leer an

* Im Discord Developer Portal muss unter **Bot → Privileged Gateway Intents** der **Message Content Intent** aktiviert sein.

## Telegram-Türklingel: Foto fehlt oder Türöffner (`/ca_door`) reagiert nicht

* **Foto fehlt:** Ergänze in `configuration.yaml`:
  ```yaml
  homeassistant:
    allowlist_external_dirs:
      - /config/chatassistant
  ```
* **`/ca_door` reagiert nicht:** Aus Sicherheitsgründen wird `chatassistant_door_unlock_requested` nur ausgelöst, wenn in den Optionen eine `telegram_chat_id` eingetragen ist.

## Android-Push zeigt nur drei Antwort-Knöpfe

* Das ist eine Systemgrenze von Android (erste Schnellantwort, *Antworten …* für eigenen Text und *Ablehnen*). Auf dem **iPhone** erscheinen durch langes Drücken auf die Mitteilung bis zu 6 Schnellantworten.

## Alte Karten-Version nach einem Update im Browser

* Oben im Kartenkopf steht direkt die aktuell geladene Version. Falls dort eine ältere Version steht: Browser-Cache leeren bzw. die Companion-App neu laden.
* Falls noch vorhanden, bitte die veraltete manuelle Ressource `/local/chatassistant/chatassistant-card.js` entfernen.

### Stationen aus der Ferne neu laden

Nach einem Update kann eine offene Seite noch die alte Karte zeigen. **Es wird erst auf Anforderung neu geladen.**

1. Lade die Karte auf deinem eigenen Gerät neu und öffne als Administrator **Stationen**. Die Liste und die Kacheln markieren veraltete Karten.
2. Tippe auf **Neu laden** bei einer Station oder bei mehreren auf **Alle veralteten neu laden**. Auch die [Aktion für Administratoren](Dienste-und-Ereignisse#chatassistantreload_cards) kann das Neuladen anfordern.
3. Unter der Station siehst du den Fortschritt und gegebenenfalls den Wartegrund. Jeder verbundene Tab der Station wartet, bis er fünf Sekunden frei war. Wenn sich Tabs einzeln anmelden, warten sie auch auf das Ende eines Gesprächs oder Babyphone-Betriebs im angemeldeten Tab. Die Weitergabe zwischen Tabs setzt voraus, dass der Browser den lokalen Austausch über `BroadcastChannel` erlaubt.

Anrufe einschließlich Klingeln, Konferenzen und Festnetz, Babyphone beim Senden oder Zuschauen, Tür- und Kameraansichten, Aufnahmen, offene ChatAssistant-Dialoge sowie ungesendete Texte und Anhänge verzögern das Neuladen. Das gilt auch für Aufnahmen und Anhänge im Xplora-Chat sowie den laufenden Medienversand im Direktchat. Schließe auch die Einstellungen von Home Assistant und den Dashboard-Editor. Eingaben in anderen Karten erkennt ChatAssistant nur im aktiven Feld. Speichere sie vorher.

- **Keine Antwort** erscheint nach 15 Sekunden. Karten ohne diese Funktion musst du beim ersten Update einmal vor Ort neu laden. Bei einer vorübergehenden Verbindungsstörung kannst du **Erneut versuchen** wählen.
- **Ältere Karte bleibt aktiv** bedeutet, dass ein Tab nicht sicher neu laden konnte oder das Update nicht angekommen ist. Jeder Tab merkt sich den Versuch pro Zielversion im Sitzungsspeicher. Ist dieser gesperrt, lädt er nicht neu. Lade die Seite am Gerät neu und leere bei Bedarf den Browser-Cache.
- **Nicht erreichbar** bedeutet, dass die Station keinen Auftrag erhalten hat. Für getrennte Geräte wird nichts vorgemerkt. Freunde und rein passive Seiten sind keine Ziele.

## Was gehört in einen Fehlerbericht?

Nenne die ChatAssistant-Version aus dem Kartenkopf, Browser oder Companion-App und die Schritte, mit denen sich der Fehler wiederholen lässt. Wenn er weiterhin auftritt, nutze den [Diagnose-Download](Datenschutz-und-DSGVO#diagnose-herunterladen).

## Warum empfange ich Nachrichten eines Freundes, kann aber nicht antworten?

Eingehende Nachrichten bestätigen nur eine Richtung. Prüft Freundemenü oder Chat auf beiden Seiten. Bei unbekanntem Namen oder gesperrter privater Adresse nutzt einen Raum-Code oder richtet auf der einladenden Seite eine externe HTTPS-Adresse ein. Im Heimnetz oder über Tailscale könnt ihr [beide Adressen gezielt freigeben](Freunde-und-Remote-Verbindungen#freunde-im-heimnetz-oder-über-tailscale). Fehlt laut QR-Hinweis die Adresse, richtet sie ein und erstellt vor dem Teilen einen neuen Code.

Prüft bei Zertifikatsfehlern Namen, Zertifikatskette und Ablaufdatum. Bleibt die Antwort aus, kontrolliert Route, Firewall und Port. Gebt die zugehörige PIN erneut ein oder fordert bei abgelaufenem oder verbrauchtem Code eine neue Einladung an. Ohne Ping-Antwort erscheint „Nicht erreichbar“. Erst eine erfolgreiche Antwort ohne Versionsangabe deutet auf eine ältere Version hin.
