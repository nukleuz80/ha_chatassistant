🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Transkription-Protokolle-und-KI)

Live call captions, automatic messenger voice message transcription, saved call transcripts, and AI summaries via Home Assistant Assist / LLMs.

## 1. Live Call Captions (since v2.9.0)

* **Consent-first (since v2.11.48):** Nothing is transcribed automatically during a call. Tapping **`⋯ → CC (Mitschreiben)`** asks the other party first; only the voices of participants who consent are transcribed, and anyone can stop it at any time.
* **Speech-to-text (STT):** The card detects speech pauses locally and sends each spoken sentence over the Home Assistant WebSocket to your configured STT engine (Home Assistant Cloud, local Whisper, etc.). Nothing is sent while muted.
* **Modes (`call_transcription`):**
  * `auto` *(default)*: Uses Home Assistant STT if available; falls back to browser speech recognition otherwise.
  * `ha`: Strictly uses Home Assistant STT (audio stays with your local engine).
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

* Under *Configure → 📞 Calls, Remote Access & Notifications*, enable **AI call summary** and choose any Home Assistant conversation agent (Assist, OpenAI, Google Gemini, Anthropic Claude, Ollama, LocalAI).
* The 1–3 sentence summary appears in the **Anrufe** tab, updates `sensor.chatassistant_hub_last_ai_call_summary` (the `transcript` attribute is excluded from the recorder for privacy), and fires `chatassistant_ai_summary_ready`.

### AI Assistant on Transcripts (since v2.11.50)

In the **Protokolle** tab, any saved transcript can be handed directly to an installed conversation agent for:
* **Summary**
* **Tasks & dates**
* **Minutes with decisions**
* **English translation**
* **Custom question** about the conversation

Results can also be downloaded directly.

## 6. Services `chatassistant.transcribe` & `chatassistant.generate_summary`

You can also transcribe audio files (from `/media`, `/config/www`, or `allowlist_external_dirs`, max **20 MB**) or messenger voice messages and summarize text from automations — see [Services & Events](Services-and-Events) and [Automations & Examples](Automations-and-Examples).
