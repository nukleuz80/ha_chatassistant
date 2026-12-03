🏠 [Start](Home) · 🇬🇧 [English version](Call-Log-Statistics-and-Push)

Haushaltsweites Anrufbuch, Statistik-Reiter, Messenger-Zähler, Push aufs Handy mit Antwort-Knöpfen, Echo-Ansagen und Lautlos-Modus.

## 1. Anrufbuch & Reiter „Statistik“ (seit v2.22.0)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_statistik.png" alt="Statistik-Reiter in Home Assistant" width="760">
</div>

* **Zentral in Home Assistant:** Jeder Anruf (lokal, Rundruf, Hauskonferenz, Freunde, Raum-Code, Festnetz) wird mit Teilnehmern, Klingel- und Gesprächsdauer sowie Status (*Angenommen*, *Verpasst*, *Abgelehnt*) gespeichert (`.storage/chatassistant.call_log`, max. **10.000 Einträge**).
* **Synchron auf allen Geräten:** Der Reiter **Anrufe** ist dadurch auf jedem Gerät identisch; frühere lokale Browser-Verläufe werden einmalig übernommen.
* **Sichtbarkeit & Aufbewahrung:** Einstellbar unter *Konfigurieren → Anrufbuch & Statistik* (Standard: **365 Tage**, `0` = unbegrenzt; Sichtbarkeit: *Nur eigene Anrufe* oder *Alle im Haushalt* – Administratoren sehen immer alle, mit Umschalter „Ich / Haushalt“).
* **Statistik-Reiter:** Gesprächszeit im Vergleich zum Vorzeitraum, Anrufe, Verpasste, Annahmequote, Rangliste *„Mit wem du sprichst“* (mit direktem Anruf-Knopf), Verlauf pro Tag/Monat, Heatmap Wochentag × Uhrzeit, Anrufarten, Geräte, Rekorde und *„Lange nicht gesprochen“* (> 14 Tage). Pro Gerät unter **⚙️ Einstellungen** ausblendbar.

## 2. Messenger-Zähler & Statistik-Sensoren (seit v2.23.0)

Unter *Konfigurieren → Anrufbuch & Statistik* lassen sich zwei optionale Erweiterungen aktivieren (beide standardmäßig aus):

* **Messenger-Nachrichten zählen:** Zählt ab dem Einschalten empfangene und gesendete Nachrichten pro Chat und Tag über alle fünf Messenger-Module. Gespeichert werden ausschließlich Zahlen und Chatnamen – **niemals Nachrichtentexte** (`.storage/chatassistant.message_stats`). Sichtbar für Administratoren im Reiter **Statistik**.
* **Statistik-Sensoren:** Legt am Hub-Gerät Sensoren für *Gesprächszeit heute*, *Gesprächszeit diesen Monat*, *Anrufe heute*, *Verpasste Anrufe heute* (mit Attribut `last_caller`) und – bei aktivem Zähler – *Nachrichten heute* (`received`, `sent`) an. Alle Tageszähler springen um Mitternacht auf `0`.

## 3. Push aufs Handy mit Antwort-Knöpfen (seit v2.25.0)

Unter *Konfigurieren → 📱 Push aufs Handy*:
* **Handys (`push_targets`):** Wähle eines oder mehrere Geräte mit Home-Assistant-Companion-App.
* **Personenbezogen (`push_own_user_only`):** Ist dies aktiv *(Standard)*, klingelt bei Anrufen auf eine bestimmte Station nur das Handy des dort angemeldeten HA-Benutzers. Wandtablets ohne Benutzer und Rundumrufe benachrichtigen weiterhin alle gewählten Handys. Gilt auch für Partner-, Freundes- und Festnetzanrufe.
* **Antwort-Knöpfe (`push_replies`):** Bis zu **10 Schnellantworten** (je max. 60 Zeichen; Vorgabe: *Geht gerade nicht*, *Bin einkaufen*, *Bin unterwegs*, *Rufe gleich zurück*).
  * Ein Tipp auf die Push öffnet ChatAssistant.
  * Ein Antwort-Knopf schickt dem Anrufer `⚡ Schnellantwort: …` in den Chat und lehnt den Anruf ab (im Anrufbuch als *Abgelehnt* vermerkt).
  * **Antworten …** erlaubt eine eigene Textnachricht.
  * **Android vs. iOS:** Android zeigt maximal **3 Aktionsknöpfe** (erste Schnellantwort, *Antworten …*, *Ablehnen*); auf dem **iPhone** erscheinen durch langes Drücken auf die Push bis zu 6 Schnellantworten + Freitext + Ablehnen.
* **Verpasster Anruf:** Wird der Anruf angenommen, verschwindet die Push automatisch. Bleibt er unbeantwortet, aktualisiert sie sich zu *„Verpasster Anruf von …“* mit Knopf **Zurückrufen** (erfordert aktives Anrufbuch).

## 4. Lautlos-Modus & Nicht stören mit Dauer (seit v2.31.0)

* **Lautlos-Modus (`⚙️ → Lautlos`):** Anrufe kommen weiterhin sichtbar an und lassen sich annehmen, aber **ohne Klingelton**, **ohne Echo-Ansage** und mit **stiller Push** (iOS `interruption-level: passive`, Android niedriger Kanal *„ChatAssistant lautlos“*).
  * Bei einem Rundruf unterbleibt die Echo-Ansage nur, wenn **alle** angerufenen Stationen lautlos sind.
  * Wählbare Dauer: `1 Stunde`, `8 Stunden`, `Bis 7 Uhr` (`morning`), `Bis zum Ausschalten` (`always`). Übersteht HA-Neustarts (`.storage/chatassistant.quiet`).
  * Jede lokale Station erhält einen Schalter `switch.chatassistant_hub_<station>_lautlos` sowie die Steuerung über `chatassistant.set_quiet` (auch wenn das Tablet gerade offline ist).
* **Nicht stören (DND):** Lehnt Anrufe aktiv ab und schließt die Station von Rundrufen aus – unter *⚙️ → Nicht stören* ebenfalls mit Dauer (`1h`, `8h`, `morning`, `always`) einstellbar.

## 5. Ansagen auf Echo-Geräten (seit v2.13.0)

Unter *Konfigurieren → 📢 Ansagen auf Echo & Benutzernamen* (benötigt die Integration **Alexa Media Player**):
* Wähle ein oder mehrere Echo-`media_player`-Geräte.
* Passe die Texte getrennt für **Anrufe** und **Hauskonferenz** an. Verfügbare Platzhalter: `{anrufer}`, `{ziel}` und `{art}` (*„Anruf“* oder *„Videoanruf“*).
* **Ruhezeit:** Optionales Zeitfenster (darf über Mitternacht gehen, z. B. `22:00` bis `07:00`), in dem keine Echo-Ansagen abgespielt werden.
