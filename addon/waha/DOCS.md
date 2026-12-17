# WAHA WhatsApp (ChatAssistant)

Verbindet dein WhatsApp-Konto als **gekoppeltes Gerät** (wie WhatsApp Web) mit
ChatAssistant. Die Chats erscheinen im Reiter „💬 Chats“ der ChatAssistant-Karte.

**Hinweis:** WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll. Das verstößt
gegen die Nutzungsbedingungen von WhatsApp. WhatsApp kann deshalb das Konto
sperren (selten, oft zeitweise, Einspruch in der App möglich); die Rufnummer
selbst bleibt nutzbar. Auslöser sind vor allem Massenversand, Nachrichten an
viele Unbekannte, Rechenzentrums-IPs und frisch aktivierte SIM-Karten. Am
sichersten zuerst mit einer Zweitnummer testen. Dein Handy bleibt Hauptgerät;
trennen jederzeit unter WhatsApp → Einstellungen → Verknüpfte Geräte.

## Einrichtung
1. In den App-Optionen einen zufälligen `api_key` (mindestens 16 Zeichen) setzen und die App starten.
2. In Home Assistant: ChatAssistant → Konfigurieren → „Messenger: WhatsApp“, Adresse `http://local-waha:3000` und denselben API-Key eintragen.
3. Im Chats-Reiter erscheint ein QR-Code. Am Handy: WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen → QR-Code scannen.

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
