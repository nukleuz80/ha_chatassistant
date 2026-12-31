🏠 [Start](Home) · 🇬🇧 [English version](Call-Log-Statistics-and-Push)

Haushaltsweites Anrufbuch, Statistik-Reiter, Messenger-Zähler, Push aufs Handy mit Antwort-Knöpfen, Echo-Ansagen und Lautlos-Modus.

## 1. Anrufbuch & Reiter „Statistik“

* **Zentral in Home Assistant:** Jeder Anruf (lokal, Rundruf, Hauskonferenz, Freunde, Raum-Code, Festnetz) wird mit Teilnehmern, Klingel- und Gesprächsdauer sowie Status (*Angenommen*, *Verpasst*, *Abgelehnt*) gespeichert (`.storage/chatassistant.call_log`, max. **10.000 Einträge**).
* **Synchron auf allen Geräten:** Der Reiter **Anrufe** nutzt den zentralen Verlauf entsprechend der gewählten Sichtbarkeit. Den Verlauf, den dein Konto in diesem Browser hat, übernimmt die Karte einmalig (bis zu 200 Einträge).
* **Mehrere Personen an einem Browser:** Die Anrufliste im Browser ist für jedes Home-Assistant-Konto getrennt, jede Person sieht dort nur ihre eigenen Anrufe. Ältere Einträge ohne Konto werden nicht mehr angezeigt. Für den Verlauf in Home Assistant gilt weiter die Sichtbarkeit, die du unten einstellst.
* **Sichtbarkeit & Aufbewahrung:** Einstellbar unter *Konfigurieren → 🔒 Datenschutz & Statistik → Anrufbuch & Statistik* (Standard: **90 Tage**, `0` = unbegrenzt; Sichtbarkeit: *Nur eigene Anrufe* oder *Alle im Haushalt* – Administratoren sehen immer alle, mit Umschalter „Ich / Haushalt“). **Festnetzanrufe sehen immer alle im Haushalt**, auch bei *Nur eigene Anrufe*.
* **Statistik-Reiter:** Gesprächszeit im Vergleich zum Vorzeitraum, Anrufe, Verpasste, Annahmequote, Rangliste *„Mit wem du sprichst“* (mit direktem Anruf-Knopf), Verlauf pro Tag/Monat, Heatmap Wochentag × Uhrzeit, Anrufarten, Geräte, Rekorde und *„Lange nicht gesprochen“* (> 14 Tage). Pro Gerät unter **⚙️ Einstellungen** ausblendbar.
* **Babyphone und Geräuschwächter:** Der Reiter zeigt Laufzeit, Starts, Alarme je Geräusch und Ausfälle. Gezählt wird immer, auch ohne Anrufbuch. Gespeichert werden nur Zahlen, Gerätekennung und Gerätename, so lange wie beim Anrufbuch eingestellt. Administratoren sehen alle Geräte, andere nur Babyphones, die sie selbst gestartet haben oder gerade ansehen dürfen. **Alle gespeicherten Einträge jetzt löschen** entfernt auch diese Zähler.
* **Neu zählen ab heute:** Ein Knopf im Reiter setzt nach einer Rückfrage den Beginn deiner Statistik auf heute, 0 Uhr. Das gilt für Anrufe, Messenger-Zähler und Babyphone, nur für dich und auf allen deinen Geräten. Ältere Zahlen, Rekorde und der Vergleich zum Vorzeitraum verschwinden aus der Ansicht. Gelöscht wird nichts, Anrufliste und Sensoren bleiben unverändert. **Alles wieder zeigen** macht es rückgängig.

## 2. Messenger-Zähler & Statistik-Sensoren

Unter *Konfigurieren → 🔒 Datenschutz & Statistik → Anrufbuch & Statistik* lassen sich zwei optionale Erweiterungen aktivieren (beide standardmäßig aus):

* **Messenger-Nachrichten zählen:** Zählt ab dem Einschalten empfangene und gesendete Nachrichten pro Chat und Tag über alle fünf Messenger-Module. Gespeichert werden ausschließlich Zahlen und Chatnamen – **niemals Nachrichtentexte** (`.storage/chatassistant.message_stats`). Sichtbar für Administratoren im Reiter **Statistik**.
* **Statistik-Sensoren:** Legt am Hub-Gerät Sensoren für *Gesprächszeit heute*, *Gesprächszeit diesen Monat*, *Anrufe heute*, *Verpasste Anrufe heute* (mit Attribut `last_caller`) und – bei aktivem Zähler – *Nachrichten heute* (`received`, `sent`) an. Alle Tageszähler springen um Mitternacht auf `0`.

## 3. Push aufs Handy mit Antwort-Knöpfen

Unter *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 📱 Push aufs Handy*:
* **Handys (`push_targets`):** Wähle eines oder mehrere Geräte mit Home-Assistant-Companion-App.
* **Personenbezogen (`push_own_user_only`):** Ist dies aktiv *(Standard)*, klingelt bei Anrufen auf eine bestimmte Station nur das Handy des dort angemeldeten HA-Benutzers. Wandtablets ohne Benutzer und Rundumrufe benachrichtigen weiterhin alle gewählten Handys. Gilt auch für Partner-, Freundes- und Festnetzanrufe.
* **Antwort-Knöpfe (`push_replies`):** Bis zu **10 Schnellantworten** (je max. 60 Zeichen; Vorgabe: *Geht gerade nicht*, *Bin einkaufen*, *Bin unterwegs*, *Rufe gleich zurück*).
  * Ein Tipp auf die Push öffnet ChatAssistant.
  * Ein Antwort-Knopf schickt dem Anrufer `⚡ Schnellantwort: …` in den Chat und lehnt den Anruf ab (im Anrufbuch als *Abgelehnt* vermerkt).
  * **Antworten …** erlaubt eine eigene Textnachricht.
  * **Android vs. iOS:** Android zeigt maximal **3 Aktionsknöpfe** (erste Schnellantwort, *Antworten …*, *Ablehnen*); auf dem **iPhone** erscheinen durch langes Drücken auf die Push bis zu 6 Schnellantworten + Freitext + Ablehnen.
* **Verpasster Anruf:** Wird der Anruf angenommen, verschwindet die Push automatisch. Bleibt er unbeantwortet, aktualisiert sie sich zu *„Verpasster Anruf von …“* mit Knopf **Zurückrufen** (erfordert aktives Anrufbuch).

## 4. Lautlos-Modus & Nicht stören mit Dauer

* **Lautlos-Modus (`⚙️ → Lautlos`):** Anrufe kommen weiterhin sichtbar an und lassen sich annehmen, aber **ohne Klingelton**, **ohne Echo-Ansage** und mit **stiller Push** (iOS `interruption-level: passive`, Android niedriger Kanal *„ChatAssistant lautlos“*).
  * Bei einem Rundruf unterbleibt die Echo-Ansage nur, wenn **alle** angerufenen Stationen lautlos sind.
  * Wählbare Dauer: `1 Stunde`, `8 Stunden`, `Bis 7 Uhr` (`morning`), `Bis zum Ausschalten` (`always`). Übersteht HA-Neustarts (`.storage/chatassistant.quiet`).
  * Jede lokale Station erhält einen Schalter `switch.chatassistant_hub_<station>_lautlos` sowie die Steuerung über `chatassistant.set_quiet` (auch wenn das Tablet gerade offline ist).
* **Nicht stören (DND):** Lehnt Anrufe aktiv ab und schließt die Station von Rundrufen aus – unter *⚙️ → Nicht stören* ebenfalls mit Dauer (`1h`, `8h`, `morning`, `always`) einstellbar.

## 5. Ansagen auf Echo-Geräten

Unter *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 📢 Ansagen auf Echo & Benutzernamen* (benötigt die Integration **Alexa Media Player**):
* Wähle ein oder mehrere Echo-`media_player`-Geräte.
* Passe die Texte getrennt für **Anrufe** und **Hauskonferenz** an. Verfügbare Platzhalter: `{anrufer}`, `{ziel}` und `{art}` (*„Anruf“* oder *„Videoanruf“*).
* **Ruhezeit:** Optionales Zeitfenster (darf über Mitternacht gehen, z. B. `22:00` bis `07:00`), in dem keine Echo-Ansagen abgespielt werden.

🧪 **Lautstärke nach Uhrzeit** ist experimentell und ab Werk aus. Mit den [Standardeinstellungen](Einstellungen) sinkt die Lautstärke von 6 ab 18 Uhr stündlich um eine Stufe bis auf 3. Nach jeder Ansage stellt ChatAssistant die vorherige Lautstärke wieder her. Unter **Ausnahmen & Echo-Lautstärke** legst du Tageswert und Minimum pro Echo fest. Audioanrufe, Videoanrufe, Hauskonferenzen und Xplora-Nachrichten können einzeln auf Tageslautstärke bleiben. Die Ruhezeit gilt auch für Ausnahmen.

## Fehlerbehebung

- **Anruf oder Statistik fehlt.** Prüfe, ob das Anrufbuch aktiv ist, der Eintrag innerhalb der Speicherdauer liegt und deine Sichtbarkeit ihn einschließt. Messenger-Zähler beginnen beim Einschalten.
- **Push oder Echo-Ansage fehlt.** Prüfe die Zielgeräte und ausgewählten Ereignisse. Prüfe auch Lautlos, Nicht stören und die eingestellte Ruhezeit für Ansagen. Mit einer Testbenachrichtigung aus Home Assistant kannst du das Benachrichtigungsziel prüfen.
- **Präsenz separat einstellen.** In der Karte setzt du den Status je Station. Administratoren können ihn für den Hub festlegen. Siehe [Präsenz-Auswahlliste](Entitäten-und-Speicher#präsenz-auswahlliste) und [`chatassistant.set_presence`](Dienste-und-Ereignisse#chatassistantset_presence).
