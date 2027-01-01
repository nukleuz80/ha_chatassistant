🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Transkription-Protokolle-und-KI)

Live call captions, automatic messenger voice message transcription, saved call transcripts, and AI summaries via Home Assistant Assist / LLMs.

## Fully local transcription

ChatAssistant uses Home Assistant speech-to-text (STT). The engine you select determines whether audio leaves your home. Cloud engines such as Nabu Casa, Google and OpenAI send audio to the provider.

1. Install the **Whisper** app in Home Assistant. For German, select `de` and the `small` or `medium-int8` model. Start the app.
2. Under **Settings → Devices & services**, configure the discovered **Wyoming** integration for Whisper.
3. In **ChatAssistant → Configure → AI & transcription → Transcription**, select **Whisper** explicitly and set captions to **Home Assistant only**. This prevents a fallback to browser speech recognition if Whisper fails.

**Vosk** uses fewer resources but is generally less accurate for free speech. **Speech-to-Phrase** only handles predefined commands. **AI summaries** process the transcript separately. Leave them disabled or choose a local conversation agent such as Ollama running a local model.

### Check your selection

The list shows **local**, **Cloud** or **unknown** based on the integration. For [Wyoming](https://www.home-assistant.io/integrations/wyoming/), make sure the connected server also runs on your home network. For **unknown**, check where the provider processes audio before recording.

Without a fixed selection, ChatAssistant uses your preferred Assist pipeline or, if it has no speech recognition configured, the Home Assistant default. This can be a cloud service. Check the current engine in the form after saving. If your card overrides the caption mode, use `transcription: ha` there.

The door assistant has its own pipeline. Check its conversation agent and speech synthesis as well. Manual mode requires Wyoming (such as Whisper and Piper) and tool-free Ollama.

## 1. Live Call Captions

* **Consent-first:** Transcription requires consent. Tapping **⋯ → Transcribe (captions)** asks the other party first; only the voices of participants who consent are transcribed, and anyone can stop it at any time.
* **Speech-to-text (STT):** The card detects speech pauses locally and sends each spoken sentence over the Home Assistant WebSocket to your configured STT engine (Home Assistant Cloud, local Whisper, etc.). Muting stops microphone audio.
* **Modes (`call_transcription`):**
  * `ha` *(default on new installs)*: Home Assistant speech recognition only. If it is missing or fails, captions stay off; the card never silently switches to the browser.
  * `auto` *(default on older, updated installs)*: Home Assistant, otherwise the browser's speech recognition.
  * `browser`: Uses the browser Web Speech API *(Chrome/Edge/Safari send audio to Google/Apple; Firefox does not support it)*.
  * `off`: Disabled.
* **Per-card override:** Set `transcription: auto | ha | browser | off` in card YAML.

### Calls to read along (for hearing loss)

In the card, open **Settings → Calls & sound → Calls to read along**. This feature is off by default. Read the notice and confirm to turn it on. The switch applies to your Home Assistant account in this browser. Use it again to turn the feature off.

* **Light signal** – While a call rings, the page pulses in your theme color every 1.6 seconds. With reduced motion you see a steady frame. The page must be open. **Do not disturb** and **Silent** suppress the signal.
* **Captions** – In station calls and conferences, the card asks for consent after connecting. Enabling the feature gives consent for your own voice. Each station decides independently. The card displays up to four entries for up to two minutes. Your card uses only Home Assistant speech recognition. Existing transcript storage settings still apply. The automatic request does not authorize AI analysis. Setting `transcription: off` on the card prevents automatic requests. Turning off reading in another tab of the same browser withdraws a pending automatic request and stops automatically started captions.
* **Typed answers** – Type below the captions and press Enter or tap the read-aloud button. You need a microphone track and Home Assistant text-to-speech. Your answer briefly replaces the microphone, even when muted. It can become part of an active transcript. If speech fails in a one-to-one station or room call and you have chat access, the card sends the answer to the call chat. Conferences and landline calls have no chat fallback.
* **Landline** – Tap **Read along** during a call and confirm **Announce and read along**. The browser checks that it sent audio during the announcement. It cannot tell whether the other person heard it. If the announcement fails, stops early or cannot be verified, tell the other person yourself before confirming **Told them – read along**. Only the other person's voice is transcribed. Tap **Read along** again or hang up to discard the text. A saved transcript requires separate consent.

Cloud services receive audio or typed answers for processing. Speech recognition can be slow or inaccurate. Do not rely on captions for emergency calls.

## 2. Landline Calls as Text

* **Opt-in only:** During an active FRITZ!Box or direct SIP call (including
  sipgate), the phone overlay shows a **Transcript** button. Recording text starts
  only after an explicit confirmation.
* **Consent notice:** The dialog reminds the user to inform the other party and
  obtain consent, and suggests a short spoken notice. This is a technical
  privacy hint, not legal advice.
* **Two speakers, no audio archive:** ChatAssistant processes the local
  microphone and remote WebRTC audio stream separately through the selected
  Home Assistant STT engine. Only text lines labelled `Me` and `Other side`
  are stored; Asterisk does not record call audio.
* **Live captions:** The landline transcript is only displayed during the call
  if **Calls to read along** is switched on.
  After hang-up it appears in **Transcripts** and links to the landline call log.
* **Availability limit:** Closing the browser/tab or losing the station
  connection provides no server-side fallback recording.

## 3. Voice Message Transcription

* Incoming voice messages in **Telegram**, **WhatsApp**, **Signal**, and **Matrix** can be transcribed automatically (configurable under *Configure → 🤖 AI & transcription → Transcription*) and displayed directly beneath the audio player.
* When auto-transcribe is off, tap **⋯ → Show transcript** on any voice message to transcribe it on demand.
* Multi-minute voice messages are split and transcribed completely.
* **Caching & privacy:** Transcripts are cached in `.storage/chatassistant.transcripts` (latest **3000 entries** only) and visible to administrators only.

<a name="4-call-transcripts--protokolle-tab"></a>

## 4. Call Transcripts & "Transcripts" Tab

When **Save call transcripts** is enabled under *Configure → 🤖 AI & transcription → Transcription*:
* While transcribing, the **Transcription** button in the call shows everything spoken so far by all participants.
* Anyone leaving a house conference early keeps the portion recorded up to that point; at the end, everyone receives the complete transcript.
* **Transcripts tab:** People who took part can read the transcript on every device where they are signed in as the same Home Assistant user (administrators see all), with the newest transcript highlighted on the **Chat** tab.
* **Search:** A search field appears once there are 5 transcripts. From two characters on it also finds what was said in the conversation and shows the matching line. Tap it to open the transcript at that place. The search runs only on your Home Assistant and only covers transcripts you may see.
* **Export:** Download as plain text (`.txt`), Markdown (`.md`), or WebVTT subtitles (`.vtt`).
* **Storage:** Saved as text files in `/config/chatassistant/transcripts/` (max **200 files**, oldest auto-pruned) alongside an index in `.storage/chatassistant.call_transcripts`.

## 5. AI Features (Call Summaries & Transcript Assistant)

### Automatic AI Call Summary

* For station calls and conferences, everyone must have agreed to AI analysis. Automatic caption requests and responses do not authorize analysis. This also applies when transcript storage is off.
* Under *Configure → 🤖 AI & transcription → 🤖 AI assistant* pick the assistant from the list of installed ones (OpenAI, Google AI, Anthropic, Ollama …) and turn on **Summarize calls automatically**. It is off by default; older, updated installs keep their previous setting.
* 🌍 Leaves your home: if the assistant is a cloud service, the whole transcript goes there.
* The 1–3 sentence summary appears in the **Calls** tab, updates `sensor.chatassistant_hub_last_ai_call_summary` (the `transcript` attribute is excluded from the recorder for privacy), and fires `chatassistant_ai_summary_ready`.

### AI Assistant on Transcripts

In the **Transcripts** tab, any saved transcript can be handed directly to an installed conversation agent for:
* **Summary**
* **Tasks & dates**
* **Minutes with decisions**
* **English translation**
* **Own question** about the transcript
* **To Brainstorm** (see below)

The assistant chosen in the options is preselected and marked "(default)"; the card remembers a different choice. If an assistant does not answer, the message names it and the reason. The AI result can be downloaded.

### Your own keywords

Note what matters to you during a call. The AI assistant pays attention to it when you evaluate the transcript.

1. Turn on writing along and tap **Transcription** in the call. In a landline call, tap **Keywords**.
2. Write a few words under **Your keywords**, for example "quote by Friday". In a call and in a transcript they are saved at once, in a landline call with **Save**.
3. Open the transcript after the call and tap **Analyse**. "with your keywords" appears above the result. You can also change them there, or add them only now.

* **Only for you.** The keywords belong to your Home Assistant user. They are neither in the transcript nor in the automatic summary, because everyone in the call receives those. Only you see the result of your evaluation, too. If several people share one user on a tablet, they see the same keywords there.
* **Only on this device.** The keywords are kept in this browser or app, not in Home Assistant. Your other devices do not have them.
* **Deletion.** The keywords disappear with the transcript. If it was deleted elsewhere, that happens the next time the transcripts load. If a user no longer signs in on the device, their keywords are removed after 30 days, as soon as someone else loads the transcripts there.
* **Translation and Brainstorm** do not use keywords. Up to 1000 characters.
* 🌍 Leaves your home: if the assistant is a cloud service, the keywords go there when you run the evaluation.

### Spelling names and terms correctly

Speech recognition often gets proper names wrong, for example "Meyer" instead of "Myer". Enter such words under *Configure → 🤖 AI & transcription → 🤖 AI assistant* in **Names and terms**.

* The AI uses this spelling in summaries, all actions on a transcript, Brainstorm suggestions and the weekly review.
* The saved transcript and the captions stay unchanged.
* Existing summaries do not change. Evaluate the transcript again if needed.
* The list holds up to 100 entries of 60 characters each.
* It helps the AI but is no guarantee. When in doubt, the AI is told to keep the word from the transcript.
* 🌍 Leaves your home: if the assistant is a cloud service, the whole list goes there with every evaluation, even if a name did not come up in the call.

### Long conversations

If a conversation does not fit into one request (from about 20,000 characters), the assistant evaluates it in parts and merges the results afterwards. This applies to the automatic summary, all actions on a transcript, your own questions and Brainstorm suggestions.
* It takes longer and needs more AI requests: at most ten for the parts and one for merging. A paid service costs accordingly more.
* If the conversation is even longer or a part fails, a ⚠️ note above the result says how many parts are missing. For saved transcripts it also names the times.

### Transcript → Brainstorm

With the [Brainstorm](https://github.com/nukleuz80/ha_brainstorm) integration installed, **To Brainstorm** lets the AI assistant find tasks, shopping items, dates and ideas in the conversation.
* For each entry it suggests one of your private Brainstorm categories, plus due date, person and priority when the conversation mentions them. If it is unsure about the category, the item is flagged for review. It then suggests a category that fits the type of entry, or *Inbox*. If neither exists, you choose the category yourself.
* Suggestions are grouped by list with checkboxes; text and category can be changed per entry. **"n to Brainstorm"** creates all checked entries at once, with the sentence from the conversation as description.
* Entries already open in Brainstorm are greyed out with "already open in …". In the transcript list 💡 with a number shows how many entries were taken over.


Automatic analysis requires a supported conversation agent **with device control disabled**. Select it under **Configure → 🤖 AI & transcription → AI assistant**. Turn on saving transcripts in **Transcription**. Brainstorm also requires the [Brainstorm integration](https://github.com/nukleuz80/ha_brainstorm) with privacy mode enabled and a private category with sync disabled.

### Automatic Brainstorm suggestions

1. In **AI assistant**, turn on the automatic search for Brainstorm suggestions. It is off by default.
2. Ask the participants to consent to AI analysis during the call. After an eligible transcript is saved, the assistant looks for tasks, shopping items, appointments and ideas. Automatic AI analysis is disabled for room-code calls. For conferences, all participants' consent must be verifiable.
3. In **Transcripts**, open the suggestions for the call. Review the text, category, due date, assignee and priority. Existing open Brainstorm items are marked. You can select, edit, add or discard suggestions. Items are created when you confirm.
4. If push is configured, participating users can get a count on their selected phones. The suggestion text appears in the card's dialog.

If suggestions are missing, check that the call was saved, all participants consented, Brainstorm privacy mode is on and the selected agent is available. If you choose a cloud agent, it receives the text and details needed for analysis.

## Weekly review

Under **Configure → 🤖 AI & transcription → Weekly review**, you can enable analysis of saved call transcripts from the previous seven days. Pick a day, time and supported AI assistant with device control disabled. The time uses Home Assistant's time zone. The default is Sunday at 6 p.m.

Administrators can also run [`chatassistant.weekly_review`](Services-and-Events#chatassistantweekly_review) on demand. The response includes the date range, transcript count, summary and open points. Matching open items in Brainstorm are flagged. The latest review is stored locally in Home Assistant. The weekly review analyses records that were saved locally, so enable it only for transcripts you may share with the selected assistant. If the review is empty, check whether any transcripts were saved in the past seven days.

## Test transcription

Under **⚙️ Settings → Calls & sound → Test transcription** you speak or type without calling anyone. Up to three people with their own names; tapping the icon sets who is speaking. **Save as transcript** stores the conversation under **Transcripts** ("Test conversation: …") so you can try the AI features.

## Services `chatassistant.transcribe` & `chatassistant.generate_summary`

You can also transcribe audio files (from `/media`, `/config/www`, or `allowlist_external_dirs`, max **20 MB**) or messenger voice messages and summarize text from automations — see [Services & Events](Services-and-Events) and [Automations & Examples](Automations-and-Examples).
