🏠 [Start](Home) · 🇬🇧 [English version](Doorbell)

Klingelt es, zeigt jede offene ChatAssistant-Station sofort das Kamerabild, auf Wunsch auf jeder Home-Assistant-Seite. Handys mit der Companion-App bekommen eine Push mit Bild, auch wenn die App zu ist. Die Tür öffnet nur ein Skript, das du freigibst.

## Einrichten

Unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🔔 Türklingel-Bild & Liveansicht** legst du pro Türklingel ein Profil an. Der Assistent schlägt Kameras, passende Klingel-Entitäten und Ereignisbilder vor und sagt, warum. Alle Felder stehen unter [Einstellungen → Türklingel](Einstellungen#5--türklingel-bild--liveansicht-doorbell).

## Overlay in der Karte und auf allen Seiten

* Als Klingelsignal sind `event.*` oder `binary_sensor.*` möglich; `event.*`
  wird bevorzugt. Beim Signal öffnen die ausgewählten verbundenen lokalen
  ChatAssistant-Stationen sofort das Overlay.
* Das letzte Ereignisbild bzw. der Kamera-Proxy erscheint zuerst; danach schaltet
  der go2rtc-WebRTC/MSE-Player nach dem ersten wirklich decodierten Frame auf
  Livevideo um.
* Bei Eufy-Kameras wird der P2P-Stream beim Klingeln parallel gestartet, wenn
  die Kamera gerade nicht streamt. So bleibt das Poster sofort sichtbar, während
  die T8200 durch den Klingelimpuls aufwacht und ihre ersten Liveframes liefert.
* Die Livequelle ist standardmäßig die Home-Assistant-`camera.*`; go2rtc bleibt
  als optionaler Advanced-Schnellpfad verfügbar.
* **Tür öffnen** verlangt genau eine Bestätigung und ruft anschließend nur das
  konfigurierte `script.*` auf. Das rohe Relais bzw. `switch.*` wird an die Karte
  nicht weitergegeben.
* Läuft bereits eine Hauskonferenz oder ein Festnetzgespräch, erscheint die
  Türklingel kompakt im persistenten Dock; der laufende Anruf bleibt bestehen.
* Mehrere gleichzeitige Klingeln bleiben getrennt und erscheinen als Profil-Tabs;
  das Öffnen bleibt immer an die gewählte Türklingel gebunden.
* Optional kann eine bereits eingerichtete Station unter **ChatAssistant →
  Einstellungen → Dieses Gerät → Türklingel auf allen HA-Seiten** den globalen
  Empfang aktivieren. Dann startet dieselbe ChatAssistant-Runtime direkt nach
  einem Seiten-Reload auch auf `/history`, `/energy`, Einstellungen oder jeder
  anderen Home-Assistant-Seite und zeigt dort das Vollbild-Overlay.
* Das ist bewusst pro Gerät und standardmäßig aus. Andere eingeloggte
  HA-Benutzer oder neue Browser werden nicht automatisch zu Klingel-Stationen.
* Wenn ein optionaler go2rtc-Stream fehlschlägt, versucht der Player nach kurzer
  Posterphase automatisch die direkte `camera.*`-Entität.
* Bei vollständig geschlossener Companion App gibt es kein Live-Overlay. Dafür
  gibt es [Push aufs Handy](#push-aufs-handy-companion-app) im Profil.
* Keine zusätzliche Aufnahme: Poster und Video bleiben auf dem
  Home-Assistant-/go2rtc-Pfad.

## Push aufs Handy (Companion-App)

Ein Profil kann Handys mit der Home-Assistant-App benachrichtigen. Die Push kommt auch an, wenn die App geschlossen oder keine Home-Assistant-Seite offen ist, also genau dann, wenn kein Overlay erscheinen kann.

* Sie zeigt das Ereignisbild, beim langen Drücken die Live-Kamera, und kommt auf dem iPhone als zeitkritisch auch im Fokus-Modus durch.
* **Ansehen** öffnet Home Assistant, wo das Overlay noch läuft.
* Optional gibt es einen Knopf **Tür öffnen**. Er braucht ein Türöffner-Skript im Profil, das Handy verlangt vorher Entsperren, und er wirkt nur, solange es klingelt (höchstens 3 Minuten). Ab Werk aus.
* Einstellen im Profil: **Push aufs Handy (Companion-App)** und **Knopf „Tür öffnen“ in der Push-Nachricht**.

> [!NOTE]
> 🌍 Verlässt das Haus: Die Push läuft über Apple bzw. Google. Ohne Namen in der Nachricht: *Datenschutz → Echo-Ansagen & Push-Nachrichten anonymisieren*.

## Ereignis für Automationen

Jedes angenommene Klingeln löst `chatassistant_doorbell_event` aus (`profile_id`, `profile_name`, `ring_entity`, `camera_entity` …), siehe [Dienste & Ereignisse](Dienste-und-Ereignisse#chatassistant_doorbell_event).

## Türklingel-Schnappschuss-Bridges (`telegram_bot` & `notify.*`)

Unabhängig von den Chat-Reitern lassen sich unter **Konfigurieren → 🌐 Fernverbindung & Raum-Code → Anruf-Meldungen über Home-Assistant-Dienste** automatische Besucherbenachrichtigungen einrichten:

* **Telegram Bridge (`telegram_bot`):** Sendet bei Klingelereignissen ein Foto aus `/config/chatassistant/snapshots/` (erfordert `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) mit Inline-Buttons:
  * `[📦 Paket ablegen]` → Sendet Schnellantwort in den Stations-Chat
  * `[⏳ Gleich da]` → Sendet Schnellantwort in den Stations-Chat
  * `[🔓 Haustür öffnen]` → Löst `chatassistant_door_unlock_requested` aus *(funktioniert aus Sicherheitsgründen nur, wenn `telegram_chat_id` gesetzt ist!)*
  * `[🚫 Beenden]` → Beendet den Rufvorgang
  * Textantworten in Telegram erscheinen direkt im Anruf-Chat der Stationen mit blauem `✈️ Telegram`-Badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Versenden Besucher-Schnappschüsse und Benachrichtigungen an hinterlegte Rufnummern.
