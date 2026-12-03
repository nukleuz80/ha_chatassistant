🏠 [Start](Home) · 🇬🇧 [English version](Transcription-Transcripts-and-AI)

Live-Untertitel im Gespräch, automatische Abschrift von Sprachnachrichten, Gesprächsprotokolle und KI-Zusammenfassungen via Home Assistant Assist / LLM.

## 1. Live-Untertitel im Gespräch (seit v2.9.0)

* **Nur mit Zustimmung (seit v2.11.48):** Im Anruf wird nichts heimlich mitgeschrieben. Ein Klick auf **`⋯ → CC (Mitschreiben)`** fragt die Gegenseite; nur wer zustimmt, dessen Stimme wird transkribiert. Jeder Teilnehmer kann das Mitschreiben jederzeit beenden.
* **Spracherkennung (STT):** Die Karte erkennt Satzpausen automatisch und sendet jeden gesprochenen Satz über Home Assistant an die gewählte STT-Integration (Home Assistant Cloud, lokales Whisper usw.). Stummgeschaltet wird nichts übertragen.
* **Modi (`call_transcription`):**
  * `auto` *(Standard)*: Nutzt Home Assistant STT, falls vorhanden; sonst Rückfall auf die Browser-Spracherkennung.
  * `ha`: Ausschließlich Home Assistant STT (Audio bleibt bei deiner lokalen Engine).
  * `browser`: Web Speech API des Browsers *(Chrome/Edge/Safari senden Audio an Google/Apple; Firefox unterstützt dies nicht)*.
  * `off`: Aus.
* **Pro Karte überschreibbar:** `transcription: auto | ha | browser | off` in der Karten-YAML.

## 2. Sprachnachrichten abschreiben

* Eingehende Sprachnachrichten in **Telegram**, **WhatsApp**, **Signal** und **Matrix** werden (sofern unter *Konfigurieren → Transkription* aktiviert) automatisch abgeschrieben und unter der Sprechblase angezeigt.
* Ist die Automatik aus, startet ein Tipp auf **`📝 Text`** die Abschrift bei Bedarf.
* Auch mehrminütige Sprachnachrichten werden in Abschnitten vollständig transkribiert.
* **Cache & Datenschutz:** Abgeschriebene Sprachnachrichten liegen zwischengespeichert in `.storage/chatassistant.transcripts` (maximal **3000 Einträge**) und sind nur für Administratoren sichtbar.

## 3. Gesprächsprotokolle & Reiter „Protokolle“ (seit v2.11.0 / v2.11.51)

Ist unter *Konfigurieren → Transkription* **Gesprächsprotokolle speichern** aktiv:
* Während des Mitschreibens öffnet der Knopf **Verlauf** oben im Gespräch den bisherigen Text aller Teilnehmer.
* Verlässt jemand eine Konferenz früher, erhält er den Teil bis zum Verlassen; am Ende bekommen alle das vollständige Protokoll.
* **Reiter „Protokolle“:** Jeder Teilnehmer sieht seine Protokolle auf allen eigenen Geräten (Administratoren sehen alle), inklusive Vorschau des neuesten Protokolls auf der Startseite und Suchfunktion ab 5 Protokollen.
* **Export:** Download als Reintext (`.txt`), Markdown (`.md`) oder Untertitel (`.vtt`).
* **Speicherort:** Textdateien unter `/config/chatassistant/transcripts/` (maximal **200 Dateien**, ältere werden automatisch gelöscht) plus Index in `.storage/chatassistant.call_transcripts`.

## 4. KI-Funktionen (Zusammenfassungen & Protokoll-Assistent)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/screenshot_history_ai_summary.svg" alt="Klingel-Historie mit Schnappschüssen und KI-Zusammenfassung" width="760">
</div>

### Automatische KI-Gesprächszusammenfassung (seit v1.8)

* Unter *Konfigurieren → 📞 Anrufe, Fernzugriff & Benachrichtigungen* lässt sich **KI-Gesprächszusammenfassung** aktivieren und ein beliebiger Home-Assistant-Conversation-Agent wählen (Home Assistant Assist, OpenAI, Google Gemini, Anthropic Claude, Ollama, LocalAI).
* Das Ergebnis (1–3 Sätze) erscheint im Reiter **Anrufe**, im Sensor `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` (das Attribut `transcript` wird aus Datenschutzgründen **nicht** im Recorder gespeichert) und löst das Event `chatassistant_ai_summary_ready` aus.

### KI-Assistent am Protokoll (seit v2.11.50)

Im Reiter **Protokolle** lässt sich jedes gespeicherte Gespräch direkt an einen installierten Conversation-Agent übergeben:
* **Zusammenfassung**
* **Aufgaben & Termine**
* **Protokoll mit Beschlüssen**
* **Englische Übersetzung**
* **Eigene Frage** an das Protokoll

Das KI-Ergebnis kann ebenfalls direkt heruntergeladen werden.

## 5. Dienst `chatassistant.transcribe` & `chatassistant.generate_summary`

Du kannst beliebige Audiodateien (aus `/media`, `/config/www` oder `allowlist_external_dirs`, max. **20 MB**) oder Messenger-Sprachnachrichten auch per Automation abschreiben und zusammenfassen – siehe [Dienste & Ereignisse](Dienste-und-Ereignisse) und [Automationen & Beispiele](Automationen-und-Beispiele).
