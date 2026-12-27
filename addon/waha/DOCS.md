# WAHA WhatsApp (ChatAssistant)

🇬🇧 [English version](#english)

Verbindet dein WhatsApp-Konto als **gekoppeltes Gerät** (wie WhatsApp Web) mit
ChatAssistant. Die Chats erscheinen im Reiter **WhatsApp** der ChatAssistant-Karte.

**Hinweis:** WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll. Das verstößt
gegen die Nutzungsbedingungen von WhatsApp. WhatsApp kann deshalb das Konto
sperren (selten, oft zeitweise, Einspruch in der App möglich); die Rufnummer
selbst bleibt nutzbar. Auslöser sind vor allem Massenversand, Nachrichten an
viele Unbekannte, Rechenzentrums-IPs und frisch aktivierte SIM-Karten. Am
sichersten zuerst mit einer Zweitnummer testen. Dein Handy bleibt Hauptgerät;
trennen jederzeit unter WhatsApp → Einstellungen → Verknüpfte Geräte.

## Einrichtung
1. In den App-Optionen einen zufälligen `api_key` (mindestens 16 Zeichen) setzen und die App starten.
2. In Home Assistant: ChatAssistant → Konfigurieren → 💬 Messenger → 🟢 WhatsApp, die vorgeschlagene Adresse prüfen (Hostname auf der Infoseite dieser App, z. B. `http://1a2b3c4d-waha:3000` aus einem Repository, `http://local-waha:3000` lokal) und denselben API-Key eintragen.
3. Im Reiter **WhatsApp** erscheint ein QR-Code. Am Handy: WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen → QR-Code scannen.

Der Port 3000 ist standardmäßig **nicht** freigegeben; ChatAssistant erreicht die
App über das interne Home-Assistant-Netz. Die Sitzung liegt in `/data/sessions`
und ist in HA-Backups enthalten.

## Aktualisieren

Die App verwendet eine feste WAHA-Version. Um eine neue Version zu nutzen,
öffne in Home Assistant unter **Einstellungen → Apps** die App **WAHA WhatsApp
(ChatAssistant)** und wähle **Aktualisieren**, sobald ein Update verfügbar ist.
Ein erneuter Build derselben App-Version verwendet denselben WAHA-Tag.

**Für die App-Pflege im Repository**

1. Auf [Docker Hub](https://hub.docker.com/r/devlikeapro/waha/tags) prüfen,
   ob beide Tags für dieselbe WAHA-Version verfügbar sind.
2. In `build.yaml` für `amd64` den Tag `gows-<Version>` und für `aarch64`
   den Tag `gows-arm-<Version>` eintragen.
3. Die App-Version in `config.yaml` erhöhen und die Änderung im
   `CHANGELOG.md` der App dokumentieren.

## English

Connects your WhatsApp account to ChatAssistant as a **linked device** (like
WhatsApp Web). The chats appear in the **WhatsApp** tab of the ChatAssistant card.

**Note:** WAHA uses the unofficial WhatsApp Web protocol. This violates the
WhatsApp terms of service. WhatsApp can therefore block the account (rarely,
often temporarily, and you can appeal in the app). The phone number itself
remains usable. The main triggers are bulk messages, messages to many strangers,
data center IPs and newly activated SIM cards. It is safest to test with a second
number first. Your phone stays the primary device. Unlink at any time under
WhatsApp → Settings → Linked devices.

### Setup
1. Set a random `api_key` (at least 16 characters) in the app options and start the app.
2. In Home Assistant, go to ChatAssistant → Configure → 💬 Messengers → 🟢 WhatsApp check the proposed address (the hostname on this app's info page, for example `http://1a2b3c4d-waha:3000` from a repository, `http://local-waha:3000` for a local app) and enter the same API key.
3. A QR code appears in the **WhatsApp** tab. On your phone, open WhatsApp → Settings → Linked devices → Link a device and scan the QR code.

Port 3000 is **not** exposed by default. ChatAssistant reaches the app through the
internal Home Assistant network. The session is stored in `/data/sessions` and is
included in HA backups.

### Updating

The app uses a fixed WAHA version. To use a new version, open the app **WAHA
WhatsApp (ChatAssistant)** in Home Assistant under **Settings → Apps** and select
**Update** as soon as an update is available. Rebuilding the same app version
uses the same WAHA tag.
