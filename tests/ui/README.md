# UI-Tests für ChatAssistant

Puppeteer öffnet die echte Karte in Chromium auf einer lokalen Mock-HA-Seite. Der Mock stellt Beispielzustände, eine Signalisierung für eingehende Anrufe und einen Direktchat bereit. Der Testserver bindet sich an die Loopback-Adresse. Seitenanfragen bleiben lokal.

Die 24 Tests decken Start, Einstellungen, die Klingelkarte bei einem eingehenden Videoanruf, das Türklingel-Dock, zwei Kamera-Reiter und ein Direktchatfenster ab. Jede Ansicht läuft in Hell und Dunkel bei 1200 × 900 und 390 × 844 Pixeln. Die Tests prüfen unter anderem die Tastaturnavigation, die Wahl des ersten Livebilds, die Akku-Pause und das gerätebezogene Ausblenden der Kamera-Reiter.

## Einrichten

Node.js 22 oder neuer und die Systembibliotheken für Chrome Headless Shell werden benötigt. Die Referenzbilder stammen von Linux x86-64. Chromium-Version, Schrift und Icons sind über die npm-Abhängigkeiten festgelegt.

```sh
cd tests/ui
npm ci --ignore-scripts
npx puppeteer browsers install
```

## Ausführen

```sh
npm test
```

`npm test` startet auch die Browser-Tests des Babyphones, zu denen es keine Referenzbilder gibt. Die Dateien laufen nacheinander, damit nie mehrere Browser gleichzeitig den Rechner belasten.

Die Suite vergleicht 40 Screenshots mit `baseline/`. Pixelmatch verwendet eine Farbtoleranz von 0,1 und ignoriert als Kantenglättung erkannte Unterschiede. Bis zu 0,1 Prozent abweichende Pixel pro Bild sind erlaubt. Bei Überschreitung stehen das aktuelle Bild und das Differenzbild in `artifacts/run-…/`. Die Testausgabe enthält die Dateipfade.

## Referenzbilder aktualisieren

```sh
npm run update
```

Nach einem erfolgreichen Lauf schreibt der Befehl die Referenzbilder nach `baseline/`. Prüfe die Bildänderungen vor dem Commit und führe anschließend `npm test` aus.

Falls Chromium in einer isolierten Entwicklungsumgebung mit `No usable sandbox` abbricht, kann den Testbefehlen `CA_UI_NO_SANDBOX=1` vorangestellt werden.

## Doku-Screenshots

`capture-doc-screenshots.mjs` erzeugt die Bilder `images/doc_*.png` und `images/en/doc_*.png` für README und Wiki, je Desktop und Handy (Babyphone nur Handy). Vorabversionen wie `-rc.23` erscheinen in den Bildern als `1.0.0`. Auf dem Handy prüft das Skript, dass nichts seitlich übersteht.

```sh
cd tests/ui
node capture-doc-screenshots.mjs
CA_DOC_ONLY=doorbell node capture-doc-screenshots.mjs   # nur eine Gruppe
```

Gruppen: `start`, `chat`, `call`, `incoming`, `doorbell`, `camera`, `babyphone`, `babyphone-music`, `babyphone-screensaver`, `reachability`, `screen-share`.
