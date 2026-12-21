# Codex-Stand: World Family Fighters + GTA Fisterra

**Stand:** 21.12.2026, ca. 09:56 Uhr (Europe/Madrid)
**Für:** ChatGPT Codex auf Lars' ACEMAGIC AX16 (Windows 11 Home)
**Von:** Eva / Muse, für Lars Blanckenhorn, Fisterra
**Zweck:** Übergabe-Datei. Codex liest diese Datei zuerst und arbeitet von
diesem Stand weiter, ohne fertige Arbeit zu wiederholen oder zu überschreiben.

> Ehrlichkeitsregel: Kein 1:1, kein AAA behaupten. Fertig = sichtgeprüft.
> Audit/Log allein reicht nicht. Annäherungen offen kennzeichnen.

---

## 0. Umgebung AX16

- ACEMAGIC AX16, Windows 11 Home, Intel N95 / UHD-Grafik (FPS-Risiko bei Lumen).
- Unreal Engine 5.8: `C:\Program Files\Epic Games\UE_5.8`
- Blender **5.2** funktioniert. Blender **4.5 ist unvollständig installiert**
  (keine blender.exe) – nicht verwenden, bis repariert.
- Codex über npm installiert.
- Laufwerk C: ca. **20,9 GB frei** (21.12.2026 nach Neustart). Platz sparen,
  keine großen Duplikate anlegen.
- Fernzugriff Eva: SSH über Tailscale. **Headless/SSH-Session 0 hat keinen
  GPU-Zugriff** – Eevee-Renders und sichtbares Öffnen von Editor/Spiel gehen
  nur in Lars' interaktiver Desktop-Sitzung.
- AX16 war 20.12. ca. 01:55 Uhr bis 21.12. morgens per SSH nicht erreichbar,
  nach Neustart am 21.12. wieder erreichbar. Energieoptionen: Schlaf
  vermeiden, wenn Render/Build läuft.
- Keine Credentials in Dateien, Commits oder Chats. Keine privaten
  ChatGPT-Links in öffentlichen Repos.

## 1. Arbeitsregeln (Lars, 20.12.2026 – verbindlich)

1. **Keine Objekte auf der Fahrbahn.** Gebäude, Tische, Zylinder, Boxen,
   Platten, Spawnpunkte gehören auf Grundriss/Gehweg/Platz. Nur Fahrzeuge
   auf Fahrspuren. Vor „fertig“ Positionen gegen Straßennetz messen.
2. **Innenraum-Kamera vor Auslieferung simulieren/testen:** Kamera darf nie
   in Wand/Decke hängen, Boom endet vor der Wand, Höhe unter Decke.
3. **NPCs/Figuren nie als Bauklötze:** Proportionen, Kopf/Gesicht, Haare,
   Kleidung, Gelenke, unterschiedliche Typen und Bewegungen sind Minimum.
4. **Keine sichtbaren Platzhalter-Blöcke** im Spiel. Fertig modellieren
   oder entfernen.
5. **Referenz zuerst:** Szene/Straße kartieren, Street View/Fotos als
   Referenz ansehen (**nichts kopieren**, keine Google-Bilder/Texturen),
   gleiche Kamerapositionen im Spiel nachstellen, vergleichen, korrigieren.
6. **„Fertig“ erst nach Sichtprüfung** (Screenshot/Render/Gerätetest durch
   Lars). Konsolenfehler-frei allein reicht nicht.
7. **Reihenfolge:** Blender → GTA-Einbau → GitHub → Unreal. Schritt erst
   nach Abschluss des vorherigen.
8. Bestehendes fortsetzen statt Duplikat bauen. Originale erst lesen.
9. Keine Kosten/Bestellungen/Veröffentlichungen ohne Lars' Freigabe.
10. Gästeoberflächen mehrsprachig ES/DE/EN von Anfang an.

## 2. GitHub

| Projekt | Öffentlich (Larchu) | Privat (Larchu4711) |
|---|---|---|
| GTA Fisterra | `Larchu/gta-fisterra` @ `10027bc0` | `Larchu4711/gta-fisterra` @ `dd9ab933` |
| World Family Fighters | `Larchu/world-family-fighters` @ `e95de266` | `Larchu4711/world-family-fighters` @ `85df01ad` |

- Eva und Codex vergleichen ihre Aktualisierungen in den Repos und
  übernehmen die bessere Umsetzung. Nicht gegenseitig überschreiben.
- Binäre GLBs/.blend/WAVs liegen nur auf dem AX16 (Connector-Limit),
  Skripte/README/C++ sind in den Repos.
- Bei `Larchu/world-family-fighters` fehlten zeitweise `arcade/`,
  `design/`, `src/`, `ue5/` – vor Push Bestand prüfen, nichts löschen.
- Private Links nur ins private Repo, öffentliche Kopien bereinigen.

---

## 3. World Family Fighters

### 3.1 Blender – fertig, sichtgeprüft (20.12.2026)

- Figuren: **Chema #0002, Larry #0001, Larry Pink-Skin** (Tekken-8-Richtung,
  von Lars bestätigt). Gesicht/Haare/Kleidung/Fäuste, Chema mit
  Sonnenbrille im Haar, je ca. 6.100 Tris, Gelenk-Objekte mit Pivots,
  Actions: Idle/Punch/Kick/Block/Hit/KO/Win.
- Dateien: `C:\Users\Lars\world-family-fighters-blender\export\`
  (`chema/larry/larry_pink` je `.glb + _anim.glb + .blend + _preview.png`,
  `manifest.json`, `poses.json`). Preview-Renders (Cycles CPU) sichtgeprüft.
- **Arena:** Neon-Bar, Regenbogen-Ring/-Logo „THE WORLD FAMILY“, Publikum
  (Silhouetten), Discokugel, Bar/DJ/Tische/Poster, 117.948 Tris,
  `arena.glb/.blend/arena_preview.png`, Preview sichtgeprüft.
- **Sounds:** 8 prozedurale WAVs (Schlag/Tritt/Block/Treffer/Whoosh/
  Glocke/K.O./Publikum-Loop) in `...\world-family-fighters-blender\sounds\`.
- Ehrlich: stilisiert, kein AAA, keine kopierten Assets.

### 3.2 Unreal 5.8 – kompiliert, Start headless ok (21.12.2026)

- Projekt: `C:\Users\Lars\WorldFamilyFightersUE\`
- C++-Module erfolgreich kompiliert (VS 18 / MSVC 14.50), FK-Gelenk-
  Animation mit Pivot-Kompensation (Import-Geometrie welt-gebaked,
  per Mesh-Bounds verifiziert).
- `setup_assets.bat` lief 20.12. 01:51 Uhr: alle GLBs/WAVs importiert,
  Level `/Game/Maps/Arena` (`Arena.umap`) gebaut, 103 Fighter-Assets +
  95 Arena-Assets, Build-Log: **Succeeded**.
- **21.12.2026 headless Spielstart getestet:** Arena-Map lädt,
  `WFFGameMode` aktiv, sauber beendet, kein Fatal Error.
- Spielinhalt: Best-of-3, Timer 60 s, Regenbogen-Lebensbalken,
  ROUND-Banner, KI + 2 Spieler, Gamepad, ES/DE/EN.
- Start für Lars: `C:\Users\Lars\WorldFamilyFightersUE\spielen.bat`
  (falls nötig vorher einmal `setup_assets.bat`, idempotent;
  Editor: `editor.bat` → Level Arena → Play).
- Steuerung: P1 A/D, W Sprung, S Block, F Schlag, G Tritt;
  P2 Pfeile, ↓ Block, ,/. Schlag/Tritt; Enter KI↔2P, P Pink-Skin,
  F1 ES / F2 DE / F3 EN, R Runde neu. Gamepad P1: Stick/D-Pad,
  A Sprung, B Block, X Schlag, Y Tritt.

### 3.3 Offen / nächste Schritte Fighters

1. **Sichtprüfung durch Lars auf dem Bildschirm** (`spielen.bat`):
   Posen-Rotationsvorzeichen sind aus Bounds/Mathematik abgeleitet,
   im Spiel noch nicht sichtgeprüft. Falls Arme gespiegelt wirken:
   nur Vorzeichen in `FighterActor.cpp` (B2UE) drehen.
2. In-Game-Screenshot machen und gegen Arena-/Figuren-Previews vergleichen.
3. Lichtkegel ggf. zu deckend, Publikum nur Silhouetten – nach Sichtprüfung
   gezielt verbessern, nicht neu bauen.
4. Sound/KI/Gamepad auf Gerät testen.
5. Danach GitHub beide Repos aktualisieren (Skripte/C++/README).

---

## 4. GTA Fisterra

Basis: Space `fisterra-3d-karte` (40 beschriftete Orte, 1.727
Kataster-Gebäude). Ziel: Fisterra so nah an echt wie möglich – Gebäude
an echter Position, echtes Straßennetz/Küstenlinie. Höhe/Fassaden/
Dachneigung/Interieurs bleiben Rekonstruktion/Annäherung.

### 4.1 Blender – Szene fertig (20.12.2026)

- Datei: `C:\Users\Lars\gta-fisterra-blender-browser\fisterra-komplett.blend`
  (79 MB, 507 Objekte, ca. 1,54 Mio. Polygone, 9 Szenen).
- 1.727 Kataster-Gebäude / 4.563 Teile an echter Position, Dachmosaik aus
  24.659 PNOA-Luftbildzellen (IGN, CC BY 4.0, Flug Aug.–Okt. 2023),
  prozedurale Fassaden, 93 km OSM-Straßen, 6.012 Bäume + 3.996 Büsche,
  Fahrzeuge, Boote, Menschen, Tiere, 8 rekonstruierte Innenräume.
- Höhen geschätzt (Etagen × 3 m), Gelände flach, keine vermessene 1:1-Karte.
- **Gebäude/Straßen-Fix (20.12.):** vorher 782 Katasterteile mit Fahrbahn
  unter Grundriss, 94 mit Straßenmittellinie im Gebäude, World-Family-Bar-
  Fassade 3,8 m in der Av. da Coruña. Nachher: Asphalt/Gehwege/Markierungen
  enden an Fassaden, Venues auf Grundrissen, Abstände positiv
  (WFB +1,16 m). Regel 1 gilt weiter für alles Neue.
- **Innenraum-Kamera-Fix (20.12.):** vorher Boom 4,78 m bei Decken
  3,4–4,1 m (Kamera in Wand/Decke). Nachher: Boom endet vor Wand, Höhe
  unter Decke, simuliert 8 Venues × 9 Positionen × 12 Richtungen ×
  4 Pitches. Visueller Innenraum-Audit/Gerätetest steht aus.
- **Figuren:** 8 Blender-Figuren (Spieler, Pilger Mann/Frau mit
  Rucksack/Stöcken, Einheimische, Fischer in Ölzeug, Kind, Ältere/r mit
  Stock), Gesicht/Haare/Kleidung/Gelenke, eigene Animationen, stilisiert,
  Gelenk-Objekte statt Skinning. Export:
  `workspace/gta-fisterra-blender-browser/export/characters/`
  (`preview_front.png`, `manifest.json`).
- **Street-View-Abgleich:** `workspace/gta-fisterra-blender-browser/docs/streetview-abgleich.md`
  – Route Av. da Coruña → Ortskern/Hafen → Kapstraße, Fehlerliste,
  Platzierungsregeln, 20 Vergleichsansichten. Referenz only, keine
  Google-Bilder kopiert. Wichtig: echter Busbahnhof = nur Kiosk +
  Steinbänke; Spiel-Asset ist zu terminalartig → korrigieren.

### 4.2 Browser-Spiel (Space `gta-fisterra`) – fertig gemeldet 20.12.

- Bauklotz-NPCs durch die 8 Blender-Figuren ersetzt.
- Screenshot-Fehler behoben: kein grauer Block vor der World Family Bar,
  Terrassen auf Gehweg, keine Zylinder/Boxen/Platten auf Fahrbahn,
  Spawn auf Gehweg, Start-Button nicht verdeckt.
- Grafik maximal im Browser: Antialiasing, Reflexionen, warmes
  Sonnenlicht, 2048er Schatten bei GRAFIK HOCH, Colour Grading, Wolken,
  Wasserreflexion. Ehrlich kein GTA-6-Niveau.
- Export: `workspace/your_files/gta-fisterra/gta-fisterra.html`,
  Snapshot: `workspace/gta-fisterra-github-snapshot/`.
- **Öffentlicher Link zeigt noch alte Version**, bis Lars erneut teilt.
- **Gerätetest durch Lars steht aus:** Av. da Coruña, GRAFIK HOCH,
  Sichtprüfung gegen Street View/Fotos, Abweichungen melden.

### 4.3 Unreal 5.8 – Level eingebaut, 0 Fehler (21.12.2026)

- Projekt: `C:\Users\Lars\GTAFisterraUE\`
- Grafik: Lumen, SkyLight, PostProcess, Nebel korrigiert, doppelte
  Actors entfernt, Figuren importiert. Komplette Gebäude/Fassaden dort
  noch nicht vollständig importiert (Stand 20.12.).
- Gameplay-Code fehlerfrei kompiliert: Spieler Idle/Walk/Run/Jump/Swim/
  Interact, Kamera mit Kollision, 7 NPCs auf Gehweg-Pfad, fahrbares
  Auto + KI-Auto auf Fahrspur, Physik-Objekte, HUD, Mission 1, Sound,
  ES/DE/EN.
- **`gameplay.bat` am 21.12.2026 ausgeführt:** Level `Fisterra.umap`
  09:38 Uhr aktualisiert, Log **Success, 0 Fehler**. Damit ist der
  letzte Blocker vom 20.12. erledigt.
- FPS-Risiko: Lumen auf N95/UHD – bei Ruckeln zuerst Lumen/Schatten
  reduzieren, nicht Inhalte löschen.

### 4.4 Offen / nächste Schritte GTA

1. **Sichtprüfung Unreal auf Lars' Bildschirm:** Level starten,
   Av. da Coruña + Ortskern/Hafen + Kapstraße abfahren, Screenshots
   gegen Street-View-Referenz (20 Ansichten im Abgleich-Dokument).
2. Busbahnhof-Asset auf Kiosk + Steinbänke zurückbauen (echter Zustand).
3. Komplette Gebäude/Fassaden in Unreal importieren (aus Blender-Szene,
   Positionen gegen Straßennetz messen, Regel 1).
4. Innenräume visuell prüfen (Kamera-Regel 2), NPC-Bewegungen/Verkehr
   im laufenden Spiel sichtprüfen.
5. Browser-Version: Lars-Gerätetest abwarten, Fehler gezielt fixen,
   dann öffentlichen Link durch Lars neu teilen lassen.
6. GitHub beide Repos nach jedem verifizierten Schritt aktualisieren.

---

## 5. Blender „Cristal“-Renders – läuft (21.12.2026)

- Lars bat, Karte und GTA Fisterra durch Blender „cristal“ zu jagen
  (kristallklar vs. Kristall-/Glas-Look nicht bestätigt, beide vorbereitet).
- Paket: `workspace/blender-cristal.zip`, 6 geplante Renders 3840×2160.
- Stand 21.12.: Paket lag **nicht** auf dem AX16, wurde nach
  `C:\Users\Lars\blender-cristal` kopiert und gestartet. Headless per SSH
  scheitert Eevee an GPU (Session 0), deshalb läuft **Blender 5.2 in Lars'
  interaktiver Sitzung**. Nach ca. 4 Minuten noch kein PNG fertig –
  6 Bilder à 3840×2160 brauchen auf dem AX16 Zeit.
- Ausgabe: `C:\Users\Lars\blender-cristal\out`, Log: `render52.log`.
- Codex-Auftrag: Fortschritt/Log prüfen, fertige PNGs sichtprüfen
  (alle vier Ränder, keine abgeschnittenen Inhalte), Ergebnis an Lars
  melden. AX16 währenddessen nicht schlafen lassen/neu starten.

## 6. Fisterra-3D-Karte (Kontext, Space `fisterra-3d-karte`)

- 40 beschriftete Orte, 1.727 Kataster-Gebäude/4.563 Teile mit Maßen,
  PNOA-Dachfarben, 6.012 Baumkronen, 3.996 Büsche/Hecken, Bodenmosaik,
  Straßen/Gehwege, Campingplatz vor der World Family Bar, Busbahnhof.
- 20.12. Reparatur: Karte zuerst bildschirmfüllend, Bedienung kompakt
  einklappbar, lokale Ansicht bleibt bei nicht ladenden Kacheln sichtbar.
  Audit/Handy-Screenshots bestanden, Lars' Sichtprüfung steht aus.
- Diese Karte ist die Basis für Gebäudepositionen in GTA Fisterra.

## 7. Prioritäten für Codex (Reihenfolge)

1. Cristal-Renders überwachen/fertigstellen, PNGs sichtprüfen.
2. Fighters: Lars-Sichtprüfung vorbereiten (`spielen.bat`), Screenshot,
   ggf. B2UE-Vorzeichen fixen.
3. GTA Unreal: Sichtprüfung, Busbahnhof korrigieren, Gebäudeimport.
4. GTA Browser: nur nach Lars' Gerätetest-Feedback ändern.
5. Nach jedem verifizierten Schritt: GitHub (beide Repos), Statusdatei
   aktualisieren, Lars kurz auf Deutsch berichten: was läuft, was
   ungetestet ist, was der eine nächste Testschritt für ihn ist.

## 8. Nicht anfassen / geparkt

- Heiligabend World Family Bar: von Lars pausiert, nichts senden.
- WLAN-Ortung Floor Is Lava: geparkt, Kamera bleibt Sensor.
- API-GPU-Testpaket: geparkt („Paket reicht“), kein Konto/Buchung.
- Originale lokale `Fisterra.html` ohne Anweisung nicht ändern.
- Keine echten Orders/Trades/Zahlungen. Krypto nur Simulation.

---

*Erstellt 21.12.2026 von Eva (Muse) aus MEMORY.md, AGENTS.md,
`workspace/world-family-fighters/STATUS.md`,
`workspace/gta-fisterra-blender-browser/docs/streetview-abgleich.md`
und den Berichten vom 20./21.12.2026. Bei Widerspruch gilt der neueste
verifizierte Stand auf dem AX16 – bitte dort prüfen, nicht raten.*
