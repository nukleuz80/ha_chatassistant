# Gerätetest-Runde D3 (für Zug 1, Mo 14.12.2026)

Version: v2.63.x · Geräte: iPhone-App, Android-App, Firefox am PC, Wandtablet (falls da: Echo Show).
Ergebnis je Punkt: ✅ / ❌ + kurz was passiert ist. Befunde meldet Jan im HA-Chat, Claude trägt sie als Zeilen ein.

## A. Muss vor dem 14.12. gehen (Kern)

| # | Test | iPhone | Android | Firefox | Tablet |
| :--- | :--- | :---: | :---: | :---: | :---: |
| A1 | Karte lädt, Version unten = 2.63.x, keine Fehlermeldung | | | | |
| A2 | Sprachanruf Gerät → Gerät: Klingeln, Annehmen, beide hören sich, Auflegen auf beiden Seiten | | | | |
| A3 | Videoanruf: Bild beidseitig, Kamera wechseln, Stummschalten | | | | |
| A4 | Klingeln auf **anderer** HA-Seite (nicht Dashboard der Karte): kleine Karte oben rechts mit Benutzerbild, Annehmen öffnet den Anruf | | | | |
| A5 | Abgelehnter / verpasster Anruf: Gegenseite bekommt Rückmeldung, Klingeln hört auf | | | | |
| A6 | Konferenz mit 3 Geräten: Einladung erscheint (auch auf Seite ohne Karte), alle hören sich | | | | |
| A7 | Einstellungen: Reiter durchklicken, eine Option ändern, Seite neu laden → bleibt gespeichert | | | | |

## B. Sollte gehen (Messenger & Extras)

| # | Test | Ergebnis |
| :--- | :--- | :--- |
| B1 | Telegram: Nachricht senden + empfangen, Bild senden | |
| B2 | Signal/WhatsApp (WAHA): Nachricht senden + empfangen | |
| B3 | Anruf-Chat: Text, Sprachnachricht, Video im Anruf | |
| B4 | Transkription/Untertitel im Anruf, danach Protokoll im Reiter Protokolle | |
| B5 | Freund (Einladungscode) anrufen bzw. Raum-Anruf über Nabu Casa (unterwegs, mobiles Netz) | |
| B6 | Echo-Ansage bei eingehendem Anruf (Ruhezeit beachten) | |
| B7 | Ohne HTTPS (lokale IP): Hinweis „nur zuhören“ statt Absturz | |

## C. Bekannte Grenzen (nicht als Fehler werten)

- iOS: Ton auf fremden Seiten erst nach einmaligem Tippen (Browser-Sperre, G1 kommt mit Zug 2).
- QR-Scan nur Android (BarcodeDetector).
- Türklingel-go2rtc bricht nach ~8 s ab (Kandidat Zug 2).
