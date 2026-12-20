# Plan: Familiengruppe über alle Messenger (#439)

Stand 20.12.2026 · Basis `beta` · Umsetzung: chatassistant-Session (auf Jans Wunsch selbst, nicht Codex)

## Ziel

Eine **Brücke** verbindet mehrere bestehende Chats aus verschiedenen Modulen
(z. B. WhatsApp-Gruppe „Familie“, Signal-Chat mit Oma, Telegram-Gruppe der Kinder).
Was in einem Chat geschrieben wird, erscheint in allen anderen:
`Oma: Kommt ihr Sonntag?`. Was in der Karte im Brücken-Reiter geschrieben
wird, geht an alle Chats der Brücke.

## Bausteine

| # | Teil | Datei | Inhalt |
|---|------|-------|--------|
| 1 | Speicher | `bridge_store.py` (neu) | `Store` mit Brücken: `id`, `name`, `members[{module, chat_id, title, enabled}]`, `media` (an/aus), `created_by` |
| 2 | Spiegel-Logik | `messenger/bridge.py` (neu) | hört auf `SIGNAL_MESSENGER_EVENT` (Typ `message`, nur eingehend), schickt an alle anderen aktiven Mitglieder per `async_send_text` / `async_send_media` |
| 3 | Schleifenschutz | `messenger/bridge.py` | eigene gesendete IDs merken (TTL-Cache je Modul/Chat), Nachrichten mit `out`/`fromMe`/`sent` ignorieren, Text mit Brücken-Präfix nie erneut spiegeln |
| 4 | Medien | `messenger/bridge.py` | Foto/Video/Sprachnachricht über `async_get_media` → `OutgoingMedia`; kann das Ziel das nicht (`MessengerError`), Hinweis `[Foto]`/`[Sprachnachricht]` mit Text |
| 5 | Antworten/Reaktionen | – | Phase 1 nicht; Antworten als Zitat-Präfix `↪ „…“` im Text |
| 6 | WebSocket | `websocket_messenger.py` | `chatassistant/bridge/list|save|delete|send` (Admin für save/delete) |
| 7 | Karte (Label `karte`) | `chatassistant-card.js` | Reiter „Familie“ (Name der Brücke): Verlauf aus allen Mitgliedern zusammengeführt, Eingabe an alle; Dialog „Brücke anlegen“ mit Chat-Auswahl aus verbundenen Modulen |
| 8 | Texte | `strings.json`, `translations/de|en.json` | Dialog, Fehler, Präfix-Standard |
| 9 | Diagnose | `diagnostics.py` | Anzahl Brücken/Mitglieder, ohne Chat-IDs |

## Regeln

- **Aus per Standard**, nur angelegte Brücken wirken; Mitglied einzeln pausierbar.
- Spiegeln nur **neue** Nachrichten ab Anlage, kein Nachladen der Historie.
- Ruhezeiten gelten nicht (nur Nachrichten), Push-Benachrichtigung der Karte wie bisher.
- Datenschutz: Hinweis im Dialog, dass Inhalte in andere Dienste kopiert werden
  (z. B. Signal → WhatsApp); kein Spiegeln aus Chats mit aktivem „verschwindende Nachrichten“.
- Drosselung: max. 20 gespiegelte Nachrichten/Minute je Brücke, sonst Pause + Log-Warnung.
- Fehler eines Ziels blockieren die anderen nicht (je Ziel `try`, Log debug/warning).

## Phasen

1. **Backend** (1–3, 6, 8, 9) + Tests `tests/ha/test_bridge.py`: Spiegeln mit Präfix,
   Schleifenschutz, pausiertes Mitglied, Drosselung, Fehler eines Ziels.
2. **Medien** (4) + Tests mit Mock-Modulen (unterstützt / nicht unterstützt).
3. **Karte** (7): Reiter, Anlege-Dialog, zusammengeführter Verlauf; Test mit Mock-HA im Scratchpad.
4. Test-HA, dann Jans HA mit echter WhatsApp-/Signal-/Telegram-Gruppe.

## Version

Funktion → nächstes `1.1.0-beta.N` auf `beta` **nach** dem Start 1.0.0 (01.01.), damit 1.0.0 stabil bleibt.
Backend darf vorher gebaut und im Test-HA erprobt werden.

## Entscheidungen (Jan 20.12.)

- Reiter heißt wie die Brücke.
- Präfix nur mit Namen: `Oma: …`.
