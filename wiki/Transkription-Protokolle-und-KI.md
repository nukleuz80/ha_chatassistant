🏠 [Start](Home) · 🇬🇧 [English version](Transcription-Transcripts-and-AI)

Live-Untertitel im Gespräch, automatische Abschrift von Sprachnachrichten, Gesprächsprotokolle und KI-Zusammenfassungen via Home Assistant Assist / LLM.

## Transkription komplett lokal

ChatAssistant nutzt die Spracherkennung (STT) von Home Assistant. Die gewählte Engine entscheidet, ob Audio das Haus verlässt. Bei Cloud-Engines wie Nabu Casa, Google oder OpenAI erhält der Anbieter das Audio.

1. Installiere die **Whisper**-App in Home Assistant. Wähle für Deutsch `de` und das Modell `small` oder `medium-int8`. Starte die App.
2. Richte unter **Einstellungen → Geräte & Dienste** die entdeckte **Wyoming**-Integration für Whisper ein.
3. Wähle in **ChatAssistant → Konfigurieren → KI & Mitschrift → Transkription** ausdrücklich **Whisper** und für Untertitel **Nur Home Assistant**. So springt bei einem Ausfall keine Browser-Spracherkennung ein.

**Vosk** braucht weniger Ressourcen, erkennt freie Sprache aber meist weniger genau. **Speech-to-Phrase** eignet sich nur für feste Befehle. Die **KI-Zusammenfassung** verarbeitet das Transkript separat. Lass sie ausgeschaltet oder wähle einen lokalen Konversationsagenten wie Ollama mit einem lokal ausgeführten Modell.

### Auswahl prüfen

Die Liste zeigt **lokal**, **Cloud** oder **unbekannt** anhand der Integration. Bei [Wyoming](https://www.home-assistant.io/integrations/wyoming/) muss auch der verbundene Server im Heimnetz arbeiten. Prüfe bei **unbekannt** vor der ersten Aufnahme, wo der Anbieter Audio verarbeitet.

Ohne feste Auswahl nutzt ChatAssistant die bevorzugte Assist-Pipeline oder, wenn dort keine Spracherkennung eingestellt ist, den HA-Standard. Dieser kann ein Cloud-Dienst sein. Prüfe nach dem Speichern die aktuelle Engine im Formular. Falls die Karte den Modus überschreibt, verwende dort `transcription: ha`.

Der Türassistent hat eine eigene Pipeline. Prüfe dort auch Konversationsagent und Sprachausgabe. Für den manuellen Betrieb benötigst du Wyoming (etwa Whisper und Piper) und Ollama ohne Werkzeuge.

## 1. Live-Untertitel im Gespräch

* **Nur mit Zustimmung:** Im Anruf wird nichts heimlich mitgeschrieben. Ein Klick auf **⋯ → Mitschreiben (Untertitel)** fragt die Gegenseite; nur wer zustimmt, dessen Stimme wird transkribiert. Jeder Teilnehmer kann das Mitschreiben jederzeit beenden.
* **Spracherkennung (STT):** Die Karte erkennt Satzpausen automatisch und sendet jeden gesprochenen Satz über Home Assistant an die gewählte STT-Integration (Home Assistant Cloud, lokales Whisper usw.). Bei stummgeschaltetem Mikrofon wird deine Stimme nicht übertragen.
* **Modi (`call_transcription`):**
  * `ha` *(Standard bei neuen Installationen)*: Nur die Spracherkennung von Home Assistant. Fehlt sie oder fällt sie aus, bleiben die Untertitel aus; die Karte schaltet nie still auf den Browser um.
  * `auto` *(Standard bei älteren, aktualisierten Installationen)*: Home Assistant, sonst die Spracherkennung des Browsers.
  * `browser`: Web Speech API des Browsers *(Chrome/Edge/Safari senden Audio an Google/Apple; Firefox unterstützt dies nicht)*.
  * `off`: Aus.
* **Pro Karte überschreibbar:** `transcription: auto | ha | browser | off` in der Karten-YAML.

### Anrufe zum Mitlesen (bei Hörverlust)

Öffne in der Karte **Einstellungen → Anrufe & Ton → Anrufe zum Mitlesen**. Die Funktion ist ab Werk aus. Lies den Hinweis und bestätige mit **Einschalten**. Die Wahl gilt für dein Home-Assistant-Konto in diesem Browser. Am selben Schalter kannst du sie wieder ausschalten.

* **Lichtsignal** – Während es klingelt, pulsiert die Seite alle 1,6 Sekunden in der Farbe deines Themes. Bei reduzierter Bewegung erscheint ein fester Rahmen. Die Seite muss geöffnet sein. Bei **Nicht stören** oder **Lautlos** bleibt das Signal aus.
* **Untertitel** – In Stationsgesprächen und Konferenzen fragt die Karte nach dem Verbinden automatisch nach Zustimmung. Mit dem Einschalten stimmst du für deine eigene Stimme zu. Jede Station entscheidet für sich. Die Karte zeigt bis zu vier Beiträge für bis zu zwei Minuten an. Deine Karte nutzt dafür ausschließlich die Spracherkennung von Home Assistant. Die bisherigen Speichereinstellungen gelten weiter. Die automatische Anfrage erteilt keine Freigabe zur KI-Auswertung. Mit `transcription: off` in der Kartenkonfiguration entfällt die automatische Anfrage. Wenn du Mitlesen in einem anderen Tab desselben Browsers ausschaltest, zieht die Karte eine offene automatische Anfrage zurück und beendet automatisch gestartetes Mitlesen.
* **Antworten tippen** – Schreib unter die Untertitel und drücke die Eingabetaste oder tippe auf das Vorlesesymbol. Du brauchst eine Mikrofonspur und eine Sprachausgabe in Home Assistant. Die Antwort ersetzt kurz das Mikrofon, auch wenn du es stummgeschaltet hast. Bei aktiver Mitschrift kann sie Teil des Protokolls werden. Scheitert das Vorlesen, sendet die Karte sie bei einem Einzelgespräch zwischen Stationen oder im Raum mit Chatberechtigung in den Anrufchat. Bei Konferenzen und im Festnetz entfällt dieser Ersatz.
* **Festnetz** – Tippe im Telefonat auf **Mitlesen** und bestätige **Ansagen und mitlesen**. Der Browser prüft, ob er während der Ansage Ton gesendet hat. Er kann nicht feststellen, ob die Gegenseite die Ansage gehört hat. Bei einer fehlenden, unterbrochenen oder technisch nicht überprüfbaren Ansage informiere die Gegenseite selbst und bestätige erst dann **Gesagt – mitlesen**. Die Karte verarbeitet nur die Stimme der Gegenseite. Erneutes Tippen auf **Mitlesen** oder Auflegen löscht den Text. **Protokoll** startet eine separate Mitschrift mit eigener Zustimmung.

Bei Cloud-Diensten gehen Ton oder getippte Antworten an den jeweiligen Anbieter. Spracherkennung kann sich verzögern und Fehler machen. Verlass dich bei Notrufen nicht auf Untertitel.

## 2. Festnetz-Telefonate als Text protokollieren

* **Bewusst einschalten:** Bei einem aktiven FRITZ!Box- oder direkten SIP-Gespräch
  (auch sipgate) erscheint im Telefon-Overlay der Knopf **Protokoll**. Das
  Mitschreiben startet nur nach einer ausdrücklichen Bestätigung.
* **Zustimmungshinweis:** Der Dialog erinnert daran, die Gegenseite vorher zu
  informieren und um Zustimmung zu bitten; eine passende mündliche Ansage wird
  vorgeschlagen. Das ist ein technischer Datenschutzhinweis, keine Rechtsberatung.
* **Zwei Sprecher, kein Audioarchiv:** ChatAssistant verarbeitet das lokale
  Mikrofon und die entfernte WebRTC-Audiospur getrennt über die ausgewählte
  Home-Assistant-STT-Engine. Gespeichert werden nur Textzeilen mit `Ich` und
  `Gegenstelle`; Asterisk zeichnet kein Audio auf.
* **Live-Untertitel:** Die Telefon-Mitschrift wird während des Gesprächs
  nur eingeblendet, wenn **Anrufe zum Mitlesen** eingeschaltet ist. Nach dem Auflegen erscheint das Ergebnis
  im Reiter **Protokolle** und ist mit dem Festnetz-Anrufverlauf verknüpft.
* **Betriebsgrenze:** Ist der Browser/Tab geschlossen oder die Station verliert
  die Verbindung, gibt es kein serverseitiges Ersatz-Recording.

## 3. Sprachnachrichten abschreiben

* Eingehende Sprachnachrichten in **Telegram**, **WhatsApp**, **Signal** und **Matrix** werden (sofern unter *Konfigurieren → 🤖 KI & Mitschrift → Transkription* aktiviert) automatisch abgeschrieben und unter der Sprechblase angezeigt.
* Ist die Automatik aus, startet ein Tipp auf **⋯ → Transkript anzeigen** die Abschrift bei Bedarf.
* Auch mehrminütige Sprachnachrichten werden in Abschnitten vollständig transkribiert.
* **Cache & Datenschutz:** Abgeschriebene Sprachnachrichten liegen zwischengespeichert in `.storage/chatassistant.transcripts` (maximal **3000 Einträge**) und sind nur für Administratoren sichtbar.

## 4. Gesprächsprotokolle & Reiter „Protokolle“

Ist unter *Konfigurieren → 🤖 KI & Mitschrift → Transkription* **Gesprächsprotokolle speichern** aktiv:
* Während des Mitschreibens öffnet der Knopf **Mitschrift** im Gespräch den bisherigen Text aller Teilnehmer.
* Verlässt jemand eine Konferenz früher, erhält er den Teil bis zum Verlassen; am Ende bekommen alle das vollständige Protokoll.
* **Reiter „Protokolle“:** Wer am Gespräch teilgenommen hat, sieht das Protokoll auf allen Geräten, auf denen er mit demselben Home-Assistant-Benutzer angemeldet ist (Administratoren sehen alle), inklusive Vorschau des neuesten Protokolls im Reiter **Chat**.
* **Suchen:** Ab 5 Protokollen erscheint ein Suchfeld. Ab zwei Zeichen findet es auch, was im Gespräch gesagt wurde, und zeigt die Fundstelle. Ein Tipp darauf öffnet das Protokoll an dieser Stelle. Gesucht wird nur auf deinem Home Assistant und nur in Protokollen, die du sehen darfst.
* **Export:** Download als Reintext (`.txt`), Markdown (`.md`) oder Untertitel (`.vtt`).
* **Speicherort:** Textdateien unter `/config/chatassistant/transcripts/` (maximal **200 Dateien**, ältere werden automatisch gelöscht) plus Index in `.storage/chatassistant.call_transcripts`.

## 5. KI-Funktionen (Zusammenfassungen & Protokoll-Assistent)

### Automatische KI-Gesprächszusammenfassung

* Bei Stationsanrufen und Konferenzen müssen alle Beteiligten der KI-Auswertung zugestimmt haben. Automatische Anfragen und Zusagen beim Mitlesen geben die Auswertung nicht frei. Das gilt auch bei ausgeschalteter Protokollspeicherung.
* Unter *Konfigurieren → 🤖 KI & Mitschrift → 🤖 KI-Assistent* wählst du den Assistenten aus der Liste der installierten (OpenAI, Google AI, Anthropic, Ollama …) und schaltest **Anrufe automatisch zusammenfassen** ein. Ab Werk ist das aus; ältere, aktualisierte Installationen behalten ihre bisherige Einstellung.
* 🌍 Verlässt das Haus: Ist der Assistent ein Cloud-Dienst, geht die ganze Mitschrift dorthin.
* Das Ergebnis (1–3 Sätze) erscheint im Reiter **Anrufe**, im Sensor `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` (das Attribut `transcript` wird aus Datenschutzgründen **nicht** im Recorder gespeichert) und löst das Event `chatassistant_ai_summary_ready` aus.

### KI-Assistent am Protokoll

Im Reiter **Protokolle** lässt sich jedes gespeicherte Gespräch direkt an einen installierten Conversation-Agent übergeben:
* **Zusammenfassung**
* **Aufgaben & Termine**
* **Protokoll mit Beschlüssen**
* **Englische Übersetzung**
* **Eigene Frage** an das Protokoll

* **Nach Brainstorm** (siehe unten)

Der in den Optionen gewählte Assistent ist vorgewählt und mit „(Standard)“ markiert; eine andere Wahl merkt sich die Karte. Antwortet ein Assistent nicht, nennt die Meldung seinen Namen und den Grund. Das KI-Ergebnis lässt sich herunterladen.

### Eigene Stichworte

Notiere dir im Gespräch, was dir wichtig ist. Der KI-Assistent achtet darauf, wenn du das Protokoll auswerten lässt.

1. Schalte das Mitschreiben ein und tippe im Gespräch auf **Mitschrift**. Im Telefonat tippst du auf **Stichworte**.
2. Schreib unter **Deine Stichworte** ein paar Wörter, zum Beispiel „Angebot bis Freitag“. Im Gespräch und am Protokoll wird sofort gespeichert, im Telefonat mit **Speichern**.
3. Öffne nach dem Gespräch das Protokoll und tippe auf **Auswerten**. Über dem Ergebnis steht „mit deinen Stichworten“. Du kannst sie dort auch ändern oder erst jetzt eintragen.

* **Nur für dich.** Die Stichworte gehören zu deinem Home-Assistant-Benutzer. Sie stehen weder im Protokoll noch in der automatischen Zusammenfassung, denn die bekommen alle Teilnehmer. Auch das Ergebnis deiner Auswertung siehst nur du. Teilen sich mehrere Personen einen Benutzer auf einem Tablet, sehen sie dort dieselben Stichworte.
* **Nur auf diesem Gerät.** Die Stichworte liegen in diesem Browser oder dieser App, nicht in Home Assistant. Auf deinen anderen Geräten fehlen sie.
* **Löschen.** Mit dem Protokoll verschwinden auch die Stichworte. Wurde es woanders gelöscht, geschieht das beim nächsten Laden der Protokolle. Meldet sich ein Benutzer auf dem Gerät nicht mehr an, werden seine Stichworte nach 30 Tagen entfernt, sobald jemand anderes dort die Protokolle lädt.
* **Übersetzung und Brainstorm** verwenden keine Stichworte. Höchstens 1000 Zeichen.
* 🌍 Verlässt das Haus: Ist der Assistent ein Cloud-Dienst, gehen die Stichworte bei deiner Auswertung dorthin.

### Namen und Begriffe richtig schreiben

Die Spracherkennung versteht Eigennamen oft falsch, zum Beispiel „Maier“ statt „Mayr“. Trage solche Wörter unter *Konfigurieren → 🤖 KI & Mitschrift → 🤖 KI-Assistent* bei **Namen und Begriffe** ein.

* Die KI verwendet diese Schreibweise in Zusammenfassungen, bei allen Aktionen am Protokoll, in Brainstorm-Vorschlägen und im Wochenrückblick.
* Die gespeicherte Mitschrift und die Untertitel bleiben unverändert.
* Schon vorhandene Zusammenfassungen ändern sich nicht. Werte das Protokoll bei Bedarf neu aus.
* Die Liste hat höchstens 100 Einträge mit je 60 Zeichen.
* Es ist eine Hilfe für die KI, keine Garantie. Ist sie unsicher, soll sie das Wort aus der Mitschrift behalten.
* 🌍 Verlässt das Haus: Ist der Assistent ein Cloud-Dienst, geht die ganze Liste bei jeder Auswertung dorthin, auch wenn ein Name im Gespräch nicht vorkam.

### Lange Gespräche

Passt ein Gespräch nicht in eine Anfrage (ab etwa 20.000 Zeichen), wertet der Assistent es in Abschnitten aus und führt die Ergebnisse danach zusammen. Das gilt für die automatische Zusammenfassung, alle Aktionen am Protokoll, eigene Fragen und Brainstorm-Vorschläge.
* Es dauert länger und braucht mehr KI-Aufrufe: höchstens zehn für die Abschnitte und einen für das Zusammenführen. Bei einem kostenpflichtigen Dienst kostet das entsprechend mehr.
* Ist das Gespräch noch länger oder scheitert ein Abschnitt, steht über dem Ergebnis ein Hinweis ⚠️, wie viele Abschnitte fehlen. Bei gespeicherten Protokollen nennt er auch die Uhrzeiten.

### Protokoll → Brainstorm

Ist die Integration [Brainstorm](https://github.com/nukleuz80/ha_brainstorm) installiert, sucht der KI-Assistent mit **Nach Brainstorm** im Gespräch Aufgaben, Einkäufe, Termine und Ideen.
* Zu jedem Eintrag schlägt er eine deiner privaten Brainstorm-Kategorien vor, dazu Fälligkeit, Person und Priorität, wenn sie im Gespräch vorkommen. Ist er sich bei der Kategorie unsicher, ist der Eintrag zur Prüfung markiert. Vorgeschlagen wird dann eine zur Art passende Kategorie oder *Inbox*. Gibt es keine davon, wählst du die Kategorie selbst.
* Die Vorschläge stehen nach Listen gruppiert mit Häkchen da; Text und Kategorie lassen sich pro Eintrag ändern. **„n nach Brainstorm“** legt alle angehakten auf einmal an, mit dem Satz aus dem Gespräch als Beschreibung.
* Was in Brainstorm schon offen ist, steht grau mit „schon offen in …“ da. In der Protokoll-Liste zeigt 💡 mit Zahl, wie viele Einträge übernommen wurden.


Die automatische Auswertung braucht einen unterstützten Conversation-Agenten **ohne Zugriff auf die Gerätesteuerung**. Wähle ihn unter **Konfigurieren → 🤖 KI & Mitschrift → KI-Assistent**. Aktiviere unter **Transkription** das Speichern von Protokollen. Für Brainstorm brauchst du außerdem die [Brainstorm-Integration](https://github.com/nukleuz80/ha_brainstorm) mit aktivem Datenschutzmodus und eine private Kategorie ohne Synchronisierung.

### Automatische Brainstorm-Vorschläge

1. Schalte unter **KI-Assistent** die automatische Suche nach Brainstorm-Vorschlägen ein. Die Option ist ab Werk aus.
2. Hole im Gespräch auch die Zustimmung zur KI-Auswertung ein. Nach dem Speichern eines geeigneten Protokolls sucht der Assistent nach Aufgaben, Einkäufen, Terminen und Ideen. Bei Raum-Code-Anrufen bleibt die automatische KI-Auswertung aus. Bei Konferenzen muss die Zustimmung aller Beteiligten überprüfbar sein.
3. Öffne in **Protokolle** die Vorschläge am Gespräch. Prüfe Text, Kategorie, Fälligkeit, Person und Priorität. Bereits offene Brainstorm-Einträge werden markiert. Du kannst Vorschläge auswählen, bearbeiten, übernehmen oder verwerfen. Einträge entstehen erst durch die Bestätigung.
4. Wenn Push eingerichtet ist, können beteiligte Benutzer auf den ausgewählten Handys einen Hinweis mit der Anzahl erhalten. Vorschlagstexte stehen im Dialog der Karte.

Wenn keine Vorschläge erscheinen, prüfe, ob das Gespräch gespeichert wurde, alle Beteiligten zugestimmt haben, Brainstorm im Datenschutzmodus ist und der gewählte Assistent verfügbar ist. Bei einem Cloud-Agenten gehen die zur Auswertung benötigten Texte und Angaben an dessen Anbieter.

## Wochenrückblick

Unter **Konfigurieren → 🤖 KI & Mitschrift → Wochenrückblick** kannst du eine Auswertung gespeicherter Gesprächsprotokolle der letzten sieben Tage einschalten. Wähle Wochentag, Uhrzeit und einen unterstützten KI-Assistenten ohne Gerätesteuerung. Die Uhrzeit gilt in der Zeitzone von Home Assistant. Standard ist Sonntag, 18 Uhr.

Als Administrator kannst du die Auswertung zusätzlich mit [`chatassistant.weekly_review`](Dienste-und-Ereignisse#chatassistantweekly_review) abrufen. Die Antwort enthält Zeitraum, Anzahl der Protokolle, Zusammenfassung und offene Punkte. Sind passende offene Einträge in Brainstorm vorhanden, werden sie gekennzeichnet. Die letzte Auswertung liegt lokal im Home-Assistant-Speicher. Der Rückblick bezieht die lokal gespeicherten Protokolle ein. Aktiviere ihn nur, wenn du diese Protokolle an den gewählten Assistenten geben darfst. Wenn der Rückblick leer ist, prüfe, ob in den letzten sieben Tagen Protokolle gespeichert wurden.

## Transkription testen

Unter **⚙️ Einstellungen → Anrufe & Ton → Transkription testen** sprichst oder tippst du, ohne jemanden anzurufen. Bis zu drei Personen mit eigenem Namen; ein Tipp auf das Symbol legt fest, wer gerade spricht. **Als Protokoll speichern** legt das Gespräch unter „Protokolle“ ab („Testgespräch: …“), damit sich die KI-Auswertung ausprobieren lässt.

## Dienste `chatassistant.transcribe` & `chatassistant.generate_summary`

Du kannst beliebige Audiodateien (aus `/media`, `/config/www` oder `allowlist_external_dirs`, max. **20 MB**) oder Messenger-Sprachnachrichten auch per Automation abschreiben und zusammenfassen – siehe [Dienste & Ereignisse](Dienste-und-Ereignisse) und [Automationen & Beispiele](Automationen-und-Beispiele).
