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
