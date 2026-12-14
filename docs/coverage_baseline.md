# Testabdeckung pro Python-Modul

Die Baseline misst `tests/ha` auf `beta` (`536552a`) am 14. Dezember 2026 mit Python 3.13.18,
Home Assistant 2026.2.3 und Coverage.py 7.10.6. Die Tests verwenden eine lokale
Home-Assistant-Testinstanz mit simulierten Diensten. [Issue #193](https://github.com/nukleuz80/ha_chatassistant/issues/193)

## Messung wiederholen

Der Befehl läuft in einer Python-3.13-Testumgebung mit den Abhängigkeiten aus dem CI-Job `ha-tests`. [CI-Workflow](../.github/workflows/ci.yml)

```bash
cd tests/ha
python -m pytest . -q -p no:cacheprovider --rootdir=. \
  --cov=../../custom_components/chatassistant --cov-branch \
  --cov-report=json:coverage.json
```

Der Job „Home Assistant Tests“ zeigt die Quoten pro Modul in seiner GitHub-Actions-Zusammenfassung.
Das Artefakt `ha-coverage` enthält denselben Bericht als Markdown und den JSON-Rohbericht mit den
fehlenden Zeilen und Zweigen. Die CI misst die Abdeckung ohne Mindestschwelle.

## Module

Die Pfade beginnen unter `custom_components/chatassistant/`. Die Tabelle ist nach Zeilenabdeckung
aufsteigend sortiert, bei Gleichstand nach Pfad. Die Quoten beziehen sich auf ausführbare Zeilen und
mögliche Zweige. Ein Gedankenstrich steht für ein Modul ohne messbare Zeilen bzw. Zweige.
„Lücke bis 95 %“ gibt an, wie viele bisher ungetestete Zeilen zusätzlich abgedeckt werden müssen,
um mindestens 95 % Zeilenabdeckung zu erreichen. Die Lücke wird vor der Rundung der Anzeige berechnet.

Über 87 Module hinweg beträgt die Abdeckung **83,7 % (17350/20734) der Zeilen** und **69,7 % (5085/7298) der Zweige**.

| Python-Modul | Zeilenabdeckung | Zweigabdeckung | Lücke bis 95 % (Zeilen) |
| --- | ---: | ---: | ---: |
| `websocket_stt.py` | 29,6 % (32/108) | 16,7 % (3/18) | 71 |
| `messenger/media.py` | 29,8 % (17/57) | 0,0 % (0/4) | 38 |
| `transcription.py` | 43,5 % (144/331) | 24,0 % (25/104) | 171 |
| `direct_chat_store.py` | 46,2 % (86/186) | 29,8 % (25/84) | 91 |
| `notify_channels.py` | 58,8 % (127/216) | 42,4 % (39/92) | 79 |
| `stt_bridge.py` | 64,7 % (11/17) | 0,0 % (0/4) | 6 |
| `snapshots.py` | 68,1 % (64/94) | 65,4 % (17/26) | 26 |
| `message_actions.py` | 69,5 % (57/82) | 47,1 % (16/34) | 21 |
| `messenger/telegram_user.py` | 69,6 % (658/945) | 62,3 % (202/324) | 240 |
| `addresses.py` | 73,6 % (95/129) | 65,9 % (29/44) | 28 |
| `session/remote_link.py` | 74,5 % (412/553) | 64,8 % (219/338) | 114 |
| `messenger/signal_cli.py` | 75,6 % (739/977) | 59,7 % (246/412) | 190 |
| `views.py` | 77,9 % (303/389) | 61,0 % (83/136) | 67 |
| `messenger/whatsapp_waha.py` | 79,0 % (854/1081) | 62,8 % (295/470) | 173 |
| `messenger/discord.py` | 80,5 % (676/840) | 63,7 % (218/342) | 122 |
| `websocket_xplora.py` | 80,9 % (551/681) | 71,9 % (184/256) | 96 |
| `ws/calls.py` | 81,1 % (300/370) | 58,6 % (41/70) | 52 |
| `dashboard_setup.py` | 81,1 % (86/106) | 60,5 % (23/38) | 15 |
| `session/calls.py` | 81,6 % (280/343) | 69,0 % (127/184) | 46 |
| `link_preview.py` | 82,1 % (238/290) | 63,5 % (61/96) | 38 |
| `messenger/matrix.py` | 82,3 % (1073/1304) | 70,1 % (387/552) | 166 |
| `error_text.py` | 82,4 % (14/17) | 75,0 % (3/4) | 3 |
| `phonebook.py` | 83,8 % (327/390) | 68,4 % (104/152) | 44 |
| `presence.py` | 84,0 % (110/131) | 67,4 % (31/46) | 15 |
| `services.py` | 84,0 % (100/119) | 54,5 % (12/22) | 14 |
| `announce.py` | 84,7 % (50/59) | 83,3 % (15/18) | 7 |
| `read_aloud.py` | 85,2 % (161/189) | 69,7 % (53/76) | 19 |
| `archive.py` | 85,2 % (462/542) | 68,2 % (146/214) | 53 |
| `call_media.py` | 85,5 % (53/62) | 68,8 % (11/16) | 6 |
| `ws/settings.py` | 86,1 % (236/274) | 74,1 % (43/58) | 25 |
| `ws/friends.py` | 86,7 % (104/120) | 75,0 % (15/20) | 10 |
| `telephony.py` | 87,0 % (604/694) | 63,9 % (156/244) | 56 |
| `logbook.py` | 87,5 % (28/32) | 60,0 % (6/10) | 3 |
| `mute_store.py` | 87,5 % (119/136) | 64,3 % (36/56) | 11 |
| `transcripts.py` | 87,8 % (172/196) | 83,3 % (55/66) | 15 |
| `websocket_messenger.py` | 88,6 % (902/1018) | 73,4 % (182/248) | 66 |
| `messenger/base.py` | 88,8 % (454/511) | 79,1 % (106/134) | 32 |
| `session_manager.py` | 89,0 % (568/638) | 65,2 % (73/112) | 39 |
| `privacy.py` | 89,5 % (128/143) | 84,1 % (37/44) | 8 |
| `session/transcript_manager.py` | 89,7 % (208/232) | 79,6 % (86/108) | 13 |
| `brainstorm_bridge.py` | 89,7 % (183/204) | 80,0 % (64/80) | 11 |
| `ws/phone.py` | 89,8 % (88/98) | 62,5 % (5/8) | 6 |
| `ringtones.py` | 89,8 % (115/128) | 67,9 % (19/28) | 7 |
| `messenger/__init__.py` | 89,9 % (382/425) | 82,6 % (152/184) | 22 |
| `starred.py` | 90,0 % (135/150) | 75,0 % (42/56) | 8 |
| `entity.py` | 90,5 % (19/21) | 100,0 % (2/2) | 1 |
| `config_flow_steps/messenger.py` | 90,6 % (212/234) | 80,5 % (66/82) | 11 |
| `doorbell.py` | 90,7 % (380/419) | 74,7 % (109/146) | 19 |
| `friend_conference.py` | 91,0 % (366/402) | 78,1 % (164/210) | 16 |
| `weekly_review.py` | 91,2 % (134/147) | 88,2 % (30/34) | 6 |
| `friends.py` | 91,3 % (230/252) | 78,2 % (61/78) | 10 |
| `push.py` | 91,5 % (226/247) | 82,6 % (71/86) | 9 |
| `session/stations.py` | 91,5 % (216/236) | 84,7 % (83/98) | 9 |
| `message_stats.py` | 93,1 % (95/102) | 80,0 % (32/40) | 2 |
| `call_log.py` | 93,3 % (264/283) | 83,6 % (97/116) | 5 |
| `config_flow_steps/calls.py` | 93,4 % (128/137) | 80,0 % (40/50) | 3 |
| `automation_context.py` | 94,0 % (171/182) | 82,4 % (84/102) | 2 |
| `transcript_index.py` | 94,1 % (128/136) | 77,3 % (34/44) | 2 |
| `friend_manager.py` | 94,4 % (170/180) | 90,9 % (60/66) | 1 |
| `ws/transcripts.py` | 94,5 % (138/146) | 87,5 % (21/24) | 1 |
| `runtime_data.py` | 94,7 % (36/38) | 75,0 % (9/12) | 1 |
| `config_flow.py` | 94,8 % (109/115) | 87,5 % (28/32) | 1 |
| `session/conference.py` | 95,2 % (118/124) | 83,3 % (45/54) | 0 |
| `switch.py` | 96,0 % (72/75) | 93,8 % (15/16) | 0 |
| `diagnostics.py` | 96,6 % (56/58) | 75,0 % (15/20) | 0 |
| `versioning.py` | 96,6 % (85/88) | 97,6 % (41/42) | 0 |
| `scheduled.py` | 97,0 % (162/167) | 82,6 % (38/46) | 0 |
| `messenger/read_markers.py` | 98,0 % (50/51) | 92,9 % (13/14) | 0 |
| `quiet.py` | 98,3 % (118/120) | 92,1 % (35/38) | 0 |
| `models.py` | 98,4 % (62/63) | 100,0 % (2/2) | 0 |
| `config_flow_steps/phone.py` | 98,5 % (64/65) | 96,7 % (29/30) | 0 |
| `sensor.py` | 98,6 % (145/147) | 90,6 % (29/32) | 0 |
| `config_flow_steps/common.py` | 98,9 % (91/92) | 100,0 % (32/32) | 0 |
| `__init__.py` | 99,2 % (131/132) | 81,2 % (13/16) | 0 |
| `backup.py` | 100,0 % (38/38) | 80,0 % (8/10) | 0 |
| `binary_sensor.py` | 100,0 % (117/117) | 100,0 % (18/18) | 0 |
| `config_flow_steps/__init__.py` | 100,0 % (8/8) | – | 0 |
| `config_flow_steps/announce.py` | 100,0 % (40/40) | 80,0 % (8/10) | 0 |
| `config_flow_steps/transcription.py` | 100,0 % (90/90) | 94,4 % (34/36) | 0 |
| `const.py` | 100,0 % (232/232) | – | 0 |
| `flush_store.py` | 100,0 % (26/26) | 100,0 % (6/6) | 0 |
| `remote_payload.py` | 100,0 % (34/34) | 94,4 % (17/18) | 0 |
| `select.py` | 100,0 % (31/31) | – | 0 |
| `session/__init__.py` | 100,0 % (7/7) | – | 0 |
| `websocket.py` | 100,0 % (15/15) | 100,0 % (2/2) | 0 |
| `ws/__init__.py` | 100,0 % (1/1) | – | 0 |
| `ws/common.py` | 100,0 % (29/29) | 100,0 % (2/2) | 0 |

## Vorschlag für die ersten Testpakete

Die fünf Pakete bündeln Module mit ähnlichen Testaufbauten. Ausgangspunkt sind die absoluten Zeilenlücken aus der Tabelle.

| Paket | Module | Gemeinsame Fixtures und Fälle |
| --- | --- | --- |
| Messenger mit HTTP-Anbindung | `messenger/matrix.py`, `messenger/signal_cli.py`, `messenger/whatsapp_waha.py`, `messenger/discord.py` | Simulierte HTTP- und WebSocket-Transporte aus den Messenger-Tests nutzen. Antworten bei Authentifizierungsfehlern, Wiederverbindungen und unerwarteten Ereignissen je Anbieter nachstellen. |
| Messenger-Verwaltung und Telegram | `messenger/__init__.py`, `messenger/base.py`, `messenger/telegram_user.py`, `websocket_messenger.py` | Geladenen ChatAssistant-Entry, HA-WebSocket-Client und simulierten Telegram-Client aus `test_live_messengers.py` bzw. `test_messenger_telegram.py` verwenden. Start- und Stoppfehler sowie Rechteprüfungen und fehlgeschlagene Nachrichtenaktionen abdecken. |
| Sitzungen und Anrufe | `session_manager.py`, `session/calls.py`, `session/remote_link.py`, `ws/calls.py` | Zwei simulierte Stationen, einen HA-WebSocket-Client und einen simulierten Partner für Signalantworten verwenden. Verbindungsabbrüche, Wiederverbindungen und das Aufräumen beendeter Sitzungen prüfen. |
| Spracherkennung und Transkription | `transcription.py`, `websocket_stt.py`, `stt_bridge.py`, `config_flow_steps/transcription.py` | Einen simulierten STT-Anbieter und Audiostream für WebSocket- und Options-Tests einsetzen. Die Aufbauten aus `test_live_tx_test.py` und `test_config_flow_steps.py` für Anbieterwechsel, Abbrüche und fehlerhafte Optionen erweitern. |
| Telefonie und Telefonbuch | `telephony.py`, `phonebook.py`, `config_flow_steps/phone.py`, `ws/phone.py` | Die simulierten AMI-, FRITZ!Box- und CardDAV-Verbindungen aus `test_live_phone.py` und `test_live_phonebook.py` nutzen. Fehler bei Anmeldung, Verbindungsaufbau und Synchronisierung sowie deren Rückmeldungen prüfen. |
