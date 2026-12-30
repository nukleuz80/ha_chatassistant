# Messenger Bridge (experimental)

Start the app manually, then enable Facebook under ChatAssistant → Messenger.
No port mapping or app options are needed. Home Assistant pairs through Supervisor.
Only use a trusted app network. Local traffic is HTTP. Keep backups private.
The private Synapse, media and bridge login persist in /data. Signing out removes
the bridge login and revokes the local access token. ChatAssistant must pair
again to access local history. Uninstall and delete app data to erase it.

Unofficial. Meta may restrict or lock your account. A second account is safest
for the first test. Two-factor sign-in lowers the risk. Never share cookies.

## Deutsch

App manuell starten, dann Facebook unter ChatAssistant → Messenger einschalten.
Keine Portfreigabe oder App-Optionen nötig. Die Kopplung läuft über Supervisor.
Nur in einem vertrauenswürdigen App-Netz nutzen. Lokaler Verkehr läuft über HTTP.
Backups schützen. Synapse, Medien und Anmeldung bleiben in /data. Abmelden
entfernt die Bridge-Anmeldung und widerruft den lokalen Zugriffstoken.
Für den Zugriff auf den lokalen Verlauf muss sich ChatAssistant erneut
koppeln. Zum Löschen des Verlaufs App deinstallieren und App-Daten löschen.

Inoffiziell. Meta kann das Konto einschränken oder sperren. Für den ersten Test
ist ein Zweitkonto am sichersten. Zwei-Faktor-Anmeldung senkt das Risiko.
Cookies niemals weitergeben.
