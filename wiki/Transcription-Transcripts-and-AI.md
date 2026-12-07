🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Transkription-Protokolle-und-KI)

Live call captions, automatic messenger voice message transcription, saved call transcripts, and AI summaries via Home Assistant Assist / LLMs.

## 1. Live Call Captions (since v2.9.0)

* **Consent-first (since v2.11.48):** Nothing is transcribed automatically during a call. Tapping **`⋯ → CC (Mitschreiben)`** asks the other party first; only the voices of participants who consent are transcribed, and anyone can stop it at any time.
* **Speech-to-text (STT):** The card detects speech pauses locally and sends each spoken sentence over the Home Assistant WebSocket to your configured STT engine (Home Assistant Cloud, local Whisper, etc.). Nothing is sent while muted.
* **Modes (`call_transcription`):**
  * `ha` *(default on new installs)*: Home Assistant speech recognition only. If it is missing or fails, captions stay off; the card never silently switches to the browser.
  * `auto` *(default on installs before v2.61.11)*: Home Assistant, otherwise the browser's speech recognition.
  * `browser`: Uses the browser Web Speech API *(Chrome/Edge/Safari send audio to Google/Apple; Firefox does not support it)*.
  * `off`: Disabled.
* **Per-card override:** Set `transcription: auto | ha | browser | off` in card YAML.

## 2. Landline Calls as Text (since v2.44.8)

* **Opt-in only:** During an active FRITZ!Box or direct SIP call (including
  sipgate), the phone overlay shows a **Protocol** button. Recording text starts
  only after an explicit confirmation.
* **Consent notice:** The dialog reminds the user to inform the other party and
  obtain consent, and suggests a short spoken notice. This is a technical
  privacy hint, not legal advice.
* **Two speakers, no audio archive:** ChatAssistant processes the local
  microphone and remote WebRTC audio stream separately through the selected
  Home Assistant STT engine. Only text lines labelled `Ich` and `Gegenstelle`
  are stored; Asterisk does not record call audio.
* **No live captions:** The landline transcript is not displayed over the call.
  After hang-up it appears in **Protokolle** and links to the landline call log.
* **Availability limit:** Closing the browser/tab or losing the station
  connection provides no server-side fallback recording.

## 3. Voice Message Transcription

* Incoming voice messages in **Telegram**, **WhatsApp**, **Signal**, and **Matrix** can be transcribed automatically (configurable under *Configure → Transcription*) and displayed directly beneath the audio player.
* When auto-transcribe is off, tap **`📝 Text`** on any voice message to transcribe it on demand.
* Multi-minute voice messages are split and transcribed completely.
* **Caching & privacy:** Transcripts are cached in `.storage/chatassistant.transcripts` (latest **3000 entries** only) and visible to administrators only.

## 4. Call Transcripts & "Protokolle" Tab (since v2.11.0 / v2.11.51)

When **Save call transcripts** is enabled under *Configure → Transcription*:
* While transcribing, the **Verlauf** (history) button at the top of the call shows everything spoken so far by all participants.
* Anyone leaving a house conference early keeps the portion recorded up to that point; at the end, everyone receives the complete transcript.
* **"Protokolle" tab:** Accessible on every device that participated (administrators see all), with the newest transcript highlighted on the Start page and built-in search once 5+ transcripts exist.
* **Export:** Download as plain text (`.txt`), Markdown (`.md`), or WebVTT subtitles (`.vtt`).
* **Storage:** Saved as text files in `/config/chatassistant/transcripts/` (max **200 files**, oldest auto-pruned) alongside an index in `.storage/chatassistant.call_transcripts`.

## 5. AI Features (Call Summaries & Transcript Assistant)

### Automatic AI Call Summary (since v1.8)

* Under *Configure → 🤖 AI assistant* pick the assistant from the list of installed ones (OpenAI, Google AI, Anthropic, Ollama …) and turn on **Summarize calls automatically**. It is off by default; installs from before v2.61.11 keep their previous setting.
* 🌍 Leaves your home: if the assistant is a cloud service, the whole transcript goes there.
* The 1–3 sentence summary appears in the **Anrufe** tab, updates `sensor.chatassistant_hub_last_ai_call_summary` (the `transcript` attribute is excluded from the recorder for privacy), and fires `chatassistant_ai_summary_ready`.

### AI Assistant on Transcripts (since v2.11.50)

In the **Protokolle** tab, any saved transcript can be handed directly to an installed conversation agent for:
* **Summary**
* **Tasks & dates**
* **Minutes with decisions**
* **English translation**
* **Own question** about the transcript
* **To Brainstorm** (see below)

The assistant chosen in the options is preselected and marked "(default)"; the card remembers a different choice. If an assistant does not answer, the message names it and the reason. The AI result can be downloaded.

### Transcript → Brainstorm

With the [Brainstorm](https://github.com/nukleuz80/ha_brainstorm) integration installed, **To Brainstorm** lets the AI assistant find tasks, shopping items, dates and ideas in the conversation.
* For each entry it suggests an existing Brainstorm category, plus due date, person and priority when the conversation mentions them. If it is unsure about the category, the entry goes to **Inbox** and is marked.
* Suggestions are grouped by list with checkboxes; text and category can be changed per entry. **"n to Brainstorm"** creates all checked entries at once, with the sentence from the conversation as description.
* Entries already open in Brainstorm are greyed out with "already open in …". In the transcript list 💡 with a number shows how many entries were taken over.

## 5a. Test transcription

Under **⚙️ Settings → This device → Test transcription** you speak or type without calling anyone. Up to three people with their own names; tapping the icon sets who is speaking. **Save as transcript** stores the conversation under "Protokolle" ("Testgespräch: …") so you can try the AI features.

## 6. Services `chatassistant.transcribe` & `chatassistant.generate_summary`

You can also transcribe audio files (from `/media`, `/config/www`, or `allowlist_external_dirs`, max **20 MB**) or messenger voice messages and summarize text from automations — see [Services & Events](Services-and-Events) and [Automations & Examples](Automations-and-Examples).
