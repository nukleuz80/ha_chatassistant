# ChatAssistant 1.1.0

[Deutsch](#deutsch) · [English](#english)

## Deutsch

Hier findest du, was sich gegenüber 1.0.1 ändert. Alle Einzelheiten stehen im [Änderungsprotokoll](../CHANGELOG_de.md).

**Starte Home Assistant nach dem Update neu.** Lade danach offene Dashboards auf allen Geräten einmal neu. Schau vorher kurz in [Das ändert sich](#das-ändert-sich), vor allem wenn du Signal mit mehreren Konten nutzt.

🧪 heißt experimentell: Die Funktion ist noch nicht breit auf echten Geräten erprobt.

### Neu: Babyphone 🧪

- **Ins Kinderzimmer sprechen.** Halte am Elterngerät den Knopf gedrückt und sprich, bis zu 60 Sekunden am Stück. Solange jemand spricht, löst das Babyphone keinen Alarm aus. Spätestens zwei Sekunden nach dem Loslassen läuft die Erkennung weiter. Ein Balken zeigt, wie laut es im Kinderzimmer ist.
- **Nachtlicht und Raumklima.** Schalte eine Lampe oder Steckdose im Kinderzimmer, auf Wunsch mit Timer. Dimmbare Lampen werden dabei langsam dunkler. Temperatur und Luftfeuchte siehst du am Elterngerät und im Bildschirmschoner. Wird es zu warm, zu kalt oder zu trocken, kann sich das Babyphone melden.
- **Livebild vergrößern.** Zoome mit zwei Fingern, Doppeltipp oder Lupe und speichere den Ausschnitt als Foto auf deinem Gerät.
- **Mehr für den Schlaf.** Zwölf neue Bildschirmschoner, fünf Schlaflieder und drei Klänge. Mit Music Assistant suchst du Einschlafmusik einfach per Name. Auf Lautsprechern wird sie in der letzten Timer-Minute leiser.
- **Der Bildschirm bleibt an,** solange am Elterngerät die Live-Ansicht offen ist.

Sprechen, Nachtlicht und Raumklima gibt es nicht, wenn die Babyphone-App die Quelle ist.

### Neu: Haustür

- **Türklingel für jede Kamera.** Richte sie als Administrator in der Karte in vier Schritten ein, auch ohne eigene Klingeltaste. Klingeln kann die Taste der Kamera, ein anderer Knopf aus Home Assistant oder ein Knopf in der Karte. Als Türöffner wählst du ein Skript oder direkt ein Schloss. Mit echten Schlössern sowie Klingeln von Reolink und Ring ist das noch nicht getestet. Sprechen über die Klingel geht weiter nur mit Eufy.
- 🧪 **QR-Klingel.** Besucher scannen ein Schild und klingeln mit dem Handy, ohne App und Konto. Du sprichst mit ihnen, oder sie hinterlassen eine Nachricht. Der QR-Code enthält die Adresse deines Home Assistant. Schalte deshalb vorher die Zwei-Faktor-Anmeldung für alle Konten ein. Ab Werk ist die QR-Klingel aus.
- 🧪 **Bekannte Gesichter.** Der autonome Türassistent begrüßt Personen mit Namen, wenn deine Gesichtserkennung sie meldet, zum Beispiel Frigate oder Double Take. Die Tür öffnet er nie. Ab Werk aus.
- **Wandtablet aufwecken.** Mit Browser Mod geht bei Anruf und Klingeln der Bildschirm an und ChatAssistant öffnet sich.

### Neu: Telefon und Messenger

- 🧪 **Telefon-Türsteher.** Nimmt am Festnetz niemand ab, fragt ein Assistent nach Name und Anliegen und schickt dir eine kurze Zusammenfassung. Nummern aus dem Telefonbuch nimmt er nie an, und Ton wird nicht gespeichert. Du brauchst die Telefon-App ab Version 2026.12.10. Er ist ab Werk aus. Prüfe vor dem Einschalten selbst, ob du ihn bei dir verwenden darfst. Mit echten Anrufen ist er noch nicht getestet.
- **Status und Stories** in WhatsApp und Telegram ansehen, veröffentlichen und löschen.
- **Messenger-Anrufe.** Die Karte zeigt Anrufe aus WhatsApp, Telegram und Signal. Annehmen kannst du sie nur am Handy, ablehnen in WhatsApp und Telegram auch in der Karte.
- **Ablaufzeit** für Nachrichten in Telegram und Signal, **Einmal ansehen** für Fotos und Videos in Signal und in Telegram-Direktchats.
- **Kanäle** haben in der Chatliste einen eigenen Filter.

### Neu: Protokolle und KI

- **Protokolle durchsuchen.** Die Suche findet jetzt auch, was gesagt wurde, und öffnet das Protokoll an dieser Stelle.
- **Lange Gespräche** wertet die KI jetzt ganz aus. Bisher fehlte die Mitte. Das dauert länger und braucht mehr KI-Anfragen.
- **Namen und Begriffe.** Trage Wörter ein, die oft falsch verstanden werden. Die KI schreibt sie dann richtig.
- **Eigene Stichworte.** Notiere beim Gespräch, was dir wichtig ist. Die KI achtet beim Auswerten besonders darauf.

Mit einem Cloud-Assistenten gehen das ganze Protokoll, die Namen und Begriffe und deine Stichworte beim Auswerten an dessen Anbieter.

### Neu: Rechte und Geräte

- **Erlaubte Bereiche je Benutzer.** Lege fest, was jemand in ChatAssistant nutzen darf, zum Beispiel ein Kind nur Chat und Xplora. Das gilt nur für ChatAssistant, nicht für andere Teile von Home Assistant. Ohne Eintrag bleibt alles wie bisher.
- **Systemcheck.** Unter **Einstellungen → Gerät** siehst du, was sich an Kamera, Verbindung und Freigaben dieses Geräts verbessern lässt. Für schwache Geräte gibt es ein sparsames Kamerabild.
- **Statistik neu zählen.** Beginne die Zählung ab heute neu, nur für dich. Du kannst es rückgängig machen.

### Das ändert sich

- **Türöffner.** Nutzt du den neuen Klingelknopf in der Karte, öffnet die Karte diese Tür nur bis etwa drei Minuten nach dem Klingeln, bei laufendem Türassistenten auch länger. Vom Gerät, auf dem zuletzt geklingelt wurde, geht es nie. Für Türklingeln ohne diesen Knopf bleibt alles wie bisher. Die Karte fragt weiter vor jedem Öffnen nach.
- **Signal.** ChatAssistant merkt sich dein Konto und wechselt nie von selbst auf ein anderes. Hat deine Signal-App mehrere Konten und ist keine Nummer eingetragen, wähle nach dem Update einmal das richtige aus. Hast du die Verbindung am Handy getrennt, koppelst du unter **Konfigurieren → Signal → Mit Handy koppeln** neu.
- **Rechte bei Aktionen.** Schränkst du einen Benutzer mit **Erlaubte Bereiche je Benutzer** ein, steuert er mit `call`, `set_presence`, `set_dnd` und `set_quiet` nur noch seine eigenen Geräte. Automationen laufen wie bisher.
- **Home Assistant nicht auf Deutsch?** Vorgaben für Push-Antworten und Ansagen, Telegram-Knöpfe, Fehlermeldungen und KI-Zusammenfassungen erscheinen jetzt auf Englisch. Eigene Texte bleiben. Auf Android entstehen dabei neue Benachrichtigungskanäle, stelle Ton und Wichtigkeit dort einmal neu ein.
- **FRITZ!Box.** Ist die verschlüsselte Verbindung eingeschaltet, lädt ChatAssistant auch das Telefonbuch nur noch verschlüsselt.

### Behoben

- **Türklingel:** Es klingelt nicht mehr, nur weil eine `event`-Entität nach einem Ausfall zurückkommt oder sich ein Attribut ändert.
- **Verpasste Festnetzanrufe** werden auch gemeldet, wenn du während des Klingelns Einstellungen speicherst.
- **Signal einrichten:** „Neue Nummer registrieren (Code per Anruf)“ lässt sich jetzt auswählen.
- **Direktchat:** Er folgt jetzt auch im hellen Design deinem Theme.
- **Dialoge:** Esc schließt nur noch das oberste Fenster.

### So läuft es bei dir

Schreib uns in einem [Issue](https://github.com/nukleuz80/ha_chatassistant/issues/new), was klappt und wo es hakt. Besonders helfen Erfahrungen mit Schlössern, Klingeln von Reolink und Ring, der QR-Klingel und dem Telefon-Türsteher.

## English

Here is what changes compared with 1.0.1. See the [changelog](../CHANGELOG.md) for every detail.

**Restart Home Assistant after the update.** Then reload open dashboards once on all devices. Take a quick look at [What changes](#what-changes) first, especially if you use Signal with several accounts.

🧪 means experimental: the feature has yet to be tried on a wide range of real devices.

### New: baby monitor 🧪

- **Talk to the nursery.** Hold the button on the parent device and talk, for up to 60 seconds in a row. While somebody talks, the baby monitor raises no alarm. Detection continues two seconds after release at the latest. A bar shows how loud it is in the nursery.
- **Night light and room climate.** Switch a lamp or smart plug in the nursery, with a timer if you like. Dimmable lamps slowly get darker with the timer. You see temperature and humidity on the parent device and on the screensaver. The baby monitor can notify you when it gets too warm, too cold or too dry.
- **Enlarge the live picture.** Zoom with two fingers, a double tap or the magnifier and save the visible part as a photo on your device.
- **More for bedtime.** Twelve new screensavers, five lullabies and three sounds. With Music Assistant, you simply search for sleep music by name. On speakers, it fades out during the last minute of the timer.
- **The screen stays on** while the live view is open on the parent device.

Talking, night light and room climate are not available when the baby monitor app is the source.

### New: front door

- **Doorbell for any camera.** As an administrator, set it up in four steps in the card, even without a doorbell button. The camera's own button, another button from Home Assistant or a button in the card can ring. As the door opener, choose a script or a lock directly. This has not been tested with real locks or with Reolink and Ring doorbells yet. Talking through the doorbell still only works with Eufy.
- 🧪 **QR doorbell.** Visitors scan a sign and ring with their phone, without an app or account. You talk to them, or they leave a message. The QR code contains the address of your Home Assistant, so turn on two-factor authentication for all accounts first. The QR doorbell is off by default.
- 🧪 **Known faces.** The autonomous door assistant greets people by name when your face recognition reports them, for example Frigate or Double Take. It never opens the door. Off by default.
- **Wake a wall tablet.** With Browser Mod, the screen switches on for calls and the doorbell, and ChatAssistant opens.

### New: phone and messengers

- 🧪 **Phone doorman.** If nobody answers the landline, an assistant asks for name and reason and sends you a short summary. It never takes calls from numbers in the phone book, and no sound is stored. You need the phone app version 2026.12.10 or later. It is off by default. Check yourself whether you may use it where you live before you switch it on. It has not been tested with real calls yet.
- **Status updates and stories** in WhatsApp and Telegram: view, publish and delete them.
- **Messenger calls.** The card shows calls from WhatsApp, Telegram and Signal. You can only answer them on your phone. In WhatsApp and Telegram, you can also reject them in the card.
- **Disappearing messages** in Telegram and Signal, **View once** for photos and videos in Signal and in Telegram direct chats.
- **Channels** have their own filter in the chat list.

### New: transcripts and AI

- **Search your transcripts.** The search now also finds what was said and opens the transcript at that point.
- **Long conversations** are now evaluated in full. Before, the middle was missing. This takes longer and needs more AI requests.
- **Names and terms.** Enter words that are often misheard, and the AI spells them correctly.
- **Own keywords.** Note what matters to you during a call. The AI pays special attention to it in the evaluation.

With a cloud assistant, the whole transcript, the names and terms and your keywords go to its provider when you run an evaluation.

### New: permissions and devices

- **Allowed areas per user.** Decide what somebody may use in ChatAssistant, for example only chat and Xplora for a child. This only applies to ChatAssistant, not to other parts of Home Assistant. Without an entry, everything stays as it was.
- **System check.** Under **Settings → Device**, you see what could be improved about this device's camera, connection and permissions. Weak devices can use an economical camera picture.
- **Restart the statistics.** Start counting again from today, only for you. You can undo it.

### What changes

- **Door opener.** If you use the new ring button in the card, the card only opens that door until about three minutes after a ring, or longer while the door assistant is talking. The device that rang last can never open it. Doorbells without this button work as before. The card still asks before every opening.
- **Signal.** ChatAssistant remembers your account and never switches to another one by itself. If your Signal app has several accounts and no number is configured, choose the right one once after the update. If you unlinked it on your phone, link again under **Configure → Signal → Link to phone**.
- **Permissions for actions.** If you restrict a user with **Allowed areas per user**, they only control their own devices with `call`, `set_presence`, `set_dnd` and `set_quiet`. Automations work as before.
- **Home Assistant not in German?** Default push replies and announcements, Telegram buttons, error messages and AI summaries now appear in English. Your own texts stay. On Android, this creates new notification channels, so set their sound and importance once again.
- **FRITZ!Box.** With the encrypted connection turned on, ChatAssistant now also loads the phone book only encrypted.

### Fixed

- **Doorbell:** It no longer rings just because an `event` entity returns after an outage or an attribute changes.
- **Missed landline calls** are also reported if you save settings while the phone is ringing.
- **Set up Signal:** “Register new number (code by call)” can now be selected.
- **Direct chat:** It now follows your theme in light mode, too.
- **Dialogs:** Esc only closes the topmost window.

### How does it work for you?

Tell us in an [issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) what works and what does not. Reports about locks, Reolink and Ring doorbells, the QR doorbell and the phone doorman are especially helpful.
