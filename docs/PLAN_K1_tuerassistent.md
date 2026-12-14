# K1 Konzept: KI-Türassistent („Haus-Sekretärin“)

> **Status:** Planungsdokument (Issue #186, Backlog K1) · **Kein Code in diesem Schritt**

## 1. Ziel & Auslöser

Klingelt es an der Tür und nimmt innerhalb der Konfigurationsfrist niemand an (oder drückt ein Bewohner im Klingeldock bzw. in der Karte auf **„KI übernimmt“**), springt ein lokaler Home-Assistant-Assist-Agent ein. Er begrüßt den Besuch über die Türstation, erfragt das Anliegen (z. B. Paket, Nachbar, Handwerker), erstellt eine knappe Zusammenfassung samt Schnappschuss für die Bewohner und bietet eine direkte Übernahme oder Ablehnung an.

---

## 2. Ablauf und Zustandsmodell

```text
[Bereit]
   │ Klingelsignal (doorbell.py)
   ▼
[Klingeln] ──(Bewohner nimmt an)──────────────────────────▶ [Live-Gespräch]
   │
   ├──(Timeout z. B. 15–20 s ODER Button „KI übernimmt“)
   ▼
[KI-Ansage & Hinweis]  (TTS: Begrüßung + Datenschutz-Hinweis)
   │
   ▼
[KI-Dialog]  (Max. 2–3 Runden: STT → Assist-Agent → TTS über Türstation)
   │   ├──(Bewohner klickt „Übernehmen“)──────────────────▶ [Live-Gespräch] (KI stoppt sofort)
   │   ├──(Bewohner klickt „Ablehnen“ / Max-Runden / Stille)
   ▼
[Zusammenfassung & Übergabe]
   ├─ Push mit Text-Zusammenfassung + Schnappschuss (push.py / snapshots.py)
   ├─ Eintrag im Anruf-/Türklingelprotokoll (call_log.py / transcripts.py)
   └─ Aktionen in Push/Karte: „Übernehmen“ (falls noch vor Tür) | „Ablehnen“
```

### Vorhandene Bausteine vs. Lücken

| Baustein | Vorhanden im Repo | Was noch fehlt |
|---|---|---|
| **Türklingel-Ereignis & Schnappschuss** | `doorbell.py`, `snapshots.py` (Snapshot-Sicherung, Timeout) | Auslöser „Timeout → KI-Übernahme“ und manuelles Signal `ki_takeover` |
| **Audio-Ein-/Ausgang Türstation** | `telephony.py` (SIP/WebRTC-Audio), `announce.py` (TTS-Ansage) | Halbdublex-Audio-Schleife (Mikrofon der Türstation → HA-STT; TTS → Lautsprecher der Türstation) inkl. Echo-/Barge-in-Unterbrechung |
| **Sprache → Text (STT)** | `stt_bridge.py`, `transcription.py`, `websocket_stt.py` | Kurze Turn-Erkennung (VAD / Stille-Ende nach ~1,5 s) statt nur Endlos-Transkription |
| **Dialog-Logik (LLM / Assist)** | HA-eigene `conversation.async_converse` / Assist-Pipeline | Dedizierter System-Prompt („kurz, höflich, max. 2 Rückfragen, keine Aktionen“) + strukturierte Zusammenfassung |
| **Benachrichtigung & Protokoll** | `push.py`, `notify_channels.py`, `call_log.py`, `transcripts.py` | Push-Typ „Türassistent-Zusammenfassung“ mit Snapshot-Anhang und Übernehmen-/Ablehnen-Buttons |
| **UI (Codex / Label `karte`)** | Türklingel-Dock & Kameraansicht in `chatassistant-card.js` | Knopf **„KI übernimmt“**, Statusbanner „KI spricht gerade …“, Übernahme-Knopf |

---

## 3. Sicherheit & Datenschutz

### Harte Sicherheitsregeln
- **Keine Türöffnung durch KI:** Der Assist-Agent erhält **keinerlei** Tool-/Entity-Zugriff (`assist_exposed` / Lock-Entities strikt blockiert). `lock.unlock` darf ausschließlich durch eine ausdrückliche Bewohner-Aktion ausgelöst werden.
- **Sofortiger Vorrang für Bewohner:** Tippt ein Bewohner auf **„Übernehmen“**, bricht die KI-Schleife (TTS + STT) innerhalb von < 300 ms ab und schaltet das Audio direkt zum Bewohner durch.
- **Runden- und Zeitlimit:** Maximal 3 Gesprächsrunden bzw. 45 Sekunden Gesamtdauer, danach freundliche Verabschiedung („Ich gebe das sofort weiter, einen Moment bitte.“).

### Datenschutz
- **Transparenz am Eingang:** Erste TTS-Ansage informiert kurz und verständlich, z. B.: *„Hallo, hier ist der digitale Türassistent. Ich leite Ihr Anliegen kurz an die Bewohner weiter.“*
- **Lokale Verarbeitung:** Standardmäßig nur lokale HA-Pipeline (Whisper/Piper + lokaler Conversation-Agent). Cloud-LLM nur nach expliziter Admin-Freigabe.
- **Speicherdauer & Opt-in:** Funktion ab Werk **aus**. Aufnahmen/Transkripte werden nur als Textzusammenfassung + bestehender Besucher-Schnappschuss (`snapshots.py`) mit derselben Aufbewahrungsfrist (Standard: kurzlebig / konfigurierbar, z. B. 7 Tage) gespeichert; Roh-Audio wird nach der Transkription verworfen.

---

## 4. Fehlerfälle & Rückfallpfade

- **Assist / LLM offline oder Timeout (> 4 s):** Feste, freundliche Standardansage per lokalem TTS/Audio-Clip (*„Momentan ist niemand erreichbar. Bitte hinterlassen Sie eine Nachricht oder versuchen Sie es später.“*) und normaler Snapshot-Push an Bewohner.
- **STT versteht nichts / Stille (> 5 s):** Einmalige Rückfrage (*„Entschuldigung, ich habe Sie nicht verstanden – worum geht es?“*), danach sauber beenden und nur Schnappschuss + Hinweis „Besuch ohne Sprachangabe“ pushen.
- **Türstation unterstützt kein Zwei-Wege-Audio:** Nur Ansage über `media_player`/Gong (falls vorhanden) oder Funktion in den Optionen für diese Türstation deaktivierbar.

---

## 5. Vorgeschlagene Optionen (Config/Options Flow)

- `doorbell_ai_enabled` (bool, Standard: `false`) – Hauptschalter
- `doorbell_ai_delay_seconds` (int, 10–45 s, Standard: `15`) – Wartezeit bis zur automatischen Übernahme
- `doorbell_ai_pipeline_id` (Select aus HA-Assist-Pipelines, Standard: aktive Standard-Pipeline)
- `doorbell_ai_greeting` (Text, begrenzt, Standard-Begrüßung mit Hinweis)
- `doorbell_ai_quiet_respect` (bool, Standard: `true`) – Ruhezeiten (`quiet.py`) berücksichtigen (z. B. sofortige Annahme ohne Klingelton im Haus)

---

## 6. Aufwandsschätzung in Phasen

1. **Phase 1 – Backend-Orchestrator & Assist-Anbindung (~M):** Zustandsmaschine in neuem Modul `doorbell_assistant.py`, Anbindung an `doorbell.py` + HA `conversation.async_converse` + `tts`/`stt`, strikt ohne Tool-Zugriff, inkl. Unit-Tests mit gemockter Pipeline.
2. **Phase 2 – Audio-Brücke & Push/Protokoll (~M–L):** Zwei-Wege-Audio-Turn-Steuerung (SIP/WebRTC-Stream ↔ STT/TTS), Zusammenfassungs-Push mit Schnappschuss und Aktionen „Übernehmen“ / „Ablehnen“.
3. **Phase 3 – Options Flow & Karten-UI (~S–M):** Einstellungen in `config_flow_steps/`, Übersetzungen sowie UI-Buttons im Türklingel-Dock (`chatassistant-card.js`, separates `karte`-Issue für Codex).

---

## 7. Offene Fragen an Jan

1. **Audio-Hardware an der Haustür:** Läuft das Zwei-Wege-Audio der Eufy-/Türstation bei euch primär über **SIP/Asterisk**, **go2rtc/WebRTC-Backchannel** oder nur **Einweg-Klingel + separater Lautsprecher**? (Bestimmt den technischen Pfad in Phase 2.)
2. **Assist-Pipeline:** Soll K1 zwingend auf einer **rein lokalen** HA-Pipeline (z. B. Ollama/Whisper/Piper) bestehen oder auch konfigurierte Cloud-Agents erlauben dürfen?
3. **Automatisch vs. nur auf Knopfdruck:** Soll die KI standardmäßig nach *X* Sekunden selbst übernehmen oder zunächst nur über den Knopf **„KI übernimmt“** starten?
