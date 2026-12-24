# Entwurf: Türklingel für jede Kamera

Stand 24.12.2026. Jan hat Stufe 1 mit allen fünf Empfehlungen freigegeben, sie ist gebaut. Stufe 2
und 3 sind noch nicht begonnen.

## Ziel

Aus jeder Kamera in Home Assistant wird in vier kurzen Schritten eine Türklingel,
auch wenn sie selbst keine Klingeltaste hat. Bestehende Türklingeln und Eufy laufen
unverändert weiter.

| Stufe | Inhalt | Voraussetzung |
|---|---|---|
| 1 | Einrichten, Klingelknopf, Türöffner, Testklingeln | beliebige Kamera |
| 2 | Sprechen über Reolink und Ring | siehe unten |
| 3 | Selbstständiger Türassistent über Reolink, Ring danach prüfen | erst nach einem Versuch am Gerät |

## Einrichtung

Nur Administratoren sehen „Türklingel einrichten“ in der Karte.

1. **Kamera:** Liste mit Bild. Kameras mit erkannter Klingeltaste stehen oben.
2. **Klingel:** erkannte Taste der Kamera, ein anderer Knopf aus Home Assistant
   oder nur ein Knopf in der Karte.
3. **Türöffner:** Schloss, Skript oder keiner.
4. **Test:** Name, Geräte, „Testklingeln“. Der Test speichert nichts und zeigt,
   auf wie vielen Geräten es geklingelt hat. Erst „Fertig“ speichert.

Alles Weitere (Push, Zeiten, Vorbereitungsskript, Türassistent, Eufy) bleibt in
den Integrationsoptionen.

## Was wiederverwendet wird

- Es entsteht ein normales Türklingel-Profil. Anzeige, Push, Verlauf und
  Testklingeln gibt es dafür schon.
- Die Kamerasuche gibt es auch. Sie muss die Klingeltaste besser von Bewegungsmeldern
  derselben Kamera unterscheiden: über die Geräteklasse „Türklingel“ und bei
  Reolink über den Sensor „Besucher“.
- Neu sind weitere Auslöser (`button`, `input_button`, Knopf in der Karte) und
  `lock` als Türöffner. Alte Profile brauchen keine Umstellung.
- Fernbedienungen ohne eigene Entität klingeln über eine Automation, die einen
  `input_button` drückt.

## Sicherheit

**Türöffner**

- Die Karte fragt vor jedem Öffnen nach. Der Server prüft, ob der angemeldete
  Benutzer genau dieses Schloss oder Skript bedienen darf.
- Ein Schloss geht nur über diesen geprüften Weg. Aus der Push-Nachricht lässt es sich
  zunächst nicht öffnen. Für Skripte bleibt die Push-Funktion, wie sie ist.
- Schlösser, die einen Code verlangen, sind in Stufe 1 nicht wählbar.
- Der Türassistent öffnet nie.

**Klingelknopf in der Karte**

- Ab Werk aus. Klingeln darf, wer angemeldet ist, die Kamera sehen darf und das
  Profil auf seinem Gerät hat. Der Server prüft das und lässt höchstens ein Klingeln
  alle zehn Sekunden zu.
- Das Gerät, auf dem geklingelt wird, zeigt kein Klingelfenster. In der Kameraansicht mit
  Klingelknopf gibt es nie „Tür öffnen“, der Knopf steht nur im Klingelfenster der anderen Geräte.
- Das ersetzt keine Rechte: Ein Tablet draußen braucht ein eigenes Benutzerkonto,
  das weder Schloss noch Skript bedienen darf, und einen Kioskmodus.

## Stufe 2: Sprechen

Home Assistant kann das inzwischen selbst, bezeichnet es aber noch als Vorschau. Geprüft
im Quelltext von Home Assistant und seiner Oberfläche, nicht an Geräten.

| | Reolink | Ring |
|---|---|---|
| Ab Home Assistant | 2026.11 | 2026.12 |
| Weg | go2rtc im Haus | Ring-Cloud |
| Kamera | Lautsprecher, Protokoll RTSP | Live-Ansicht der Integration |

- Zusätzlich nötig: HTTPS und der eingeschaltete Labs-Schalter für Zwei-Wege-Audio
  der Kamera.
- Die Karte fragt `camera/capabilities` ab und zeigt „Sprechen“ nur, wenn Home
  Assistant es für diese Kamera meldet. Sonst steht dort kurz, was fehlt.
- Gesprochen wird über `camera/webrtc/offer` und `camera/webrtc/candidate`. Diese
  Befehle stehen auch eigenen Karten offen. Die internen Bauteile der Oberfläche
  nutzen wir dafür nicht, weil sie sich leichter ändern.
- Diese Befehle prüfen im gelesenen Code keine Rechte an der einzelnen Kamera.
  Unser Knopf richtet sich nach den Rechten, sperrt die Schnittstelle von Home
  Assistant aber nicht.
- Das Mikrofon geht erst beim Tippen an. Es geht beim Beenden, Schließen und Verlassen
  der Seite wieder aus.
- Eufy behält seinen eigenen Weg.

Kameras ohne Lautsprecher bleiben nutzbar, nur ohne Sprechen. Dazu gehört nach
[Datenblatt](https://cdn.reolink.com/files/docs/specs/RLC-410W-4MP-IP-Camera-Specifications.pdf)
die Reolink RLC-410W: Es nennt nur Tonaufnahme. Kameras, die über ONVIF eingebunden
sind, melden in Home Assistant kein Zwei-Wege-Audio. Reolink-Kameras brauchen dafür
die Reolink-Integration.

## Stufe 3: Türassistent

Hier muss der Server sprechen und zuhören, nicht der Browser.

- **Reolink:** go2rtc kann Audiodateien auf Kameras mit Rückkanal abspielen
  (`POST /api/streams`). Der von Home Assistant mitgelieferte Dienst lässt diesen
  Pfad zu, aber es gibt keine öffentliche Schnittstelle für Integrationen. Ob wir
  ihn sauber erreichen oder ein eigenes go2rtc nötig ist, klärt ein Versuch.
- **Ring:** Home Assistant bietet nur die WebRTC-Verbindung über die Cloud. Der
  Server müsste selbst Teilnehmer sein. Das ist deutlich mehr Aufwand.
- Regeln, Ansagen und Datenschutz des Türassistenten bleiben gleich.

## Grenzen

- Mit einer Reolink- oder Ring-Türklingel ist nichts davon getestet. Vor Stufe 2 und 3
  braucht es je ein Gerät oder Tester aus der Beta.
- Der Rückkanal hängt bei Reolink von Modell und Firmware ab. In Foren wird von
  Problemen berichtet.
- Weil Home Assistant die Funktion als Vorschau führt, kann sie sich ändern. In der
  Karte steht deshalb „Experimentell“.

## Entscheidungen

Jan hat alle fünf Empfehlungen angenommen.

1. **Wo einrichten?** Empfehlung: in der Karte, nur für Administratoren. In den
   Integrationsoptionen ginge es auch, dort aber ohne Kamerabilder und mit den
   Standardfeldern von Home Assistant.
2. **Wer darf in der Karte klingeln?** Empfehlung: jeder angemeldete Benutzer, der die
   Kamera sehen darf, und nur bei eingeschaltetem Knopf.
3. **Schloss auch aus der Push-Nachricht öffnen?** Empfehlung: nein, vorerst nur in
   der Karte mit Rückfrage.
4. **Schloss aufschließen oder Tür aufziehen?** Manche Schlösser können beides.
   Empfehlung: aufschließen als Vorgabe, Aufziehen nur nach bewusster Auswahl.
5. **Wer darf sprechen?** Bei Eufy heute nur Administratoren. Empfehlung für Reolink
   und Ring: jeder, der die Kamera in Home Assistant bedienen darf. Eufy bleibt.
