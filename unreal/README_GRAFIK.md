# GTA Fisterra UE – Grafik (Stand 20.12.2026)

Gesetzt per `Scripts/grafik_verbessern.py` (headless, idempotent),
Ergebnis in `grafik_ergebnis.txt`, Log in `grafik.log`.
Backup vor Änderung: `Saved/Backup_Grafik_*/` (Level + Config + Content/Fisterra).

## Was aktiv ist
- **Lumen GI + Lumen-Reflexionen** (Software-Lumen, kein Hardware-RT – AX16 ist Intel N95/UHD),
  Mesh Distance Fields an, PostProcess-Qualität moderat (Final Gather/Reflexion 0.6,
  Sichtweite 1,2 km).
- **Sonne** `Sonne_Fisterra`: Intensität 5, warmweiß, Pitch −47°/Yaw 40°,
  Atmosphere Sun Light, Schatten 400 m, 4 Cascades, Contact Shadows.
  Virtual Shadow Maps aus (CSM ist auf der UHD leichter), max. 2048.
- **SkyAtmosphere** + neues **SkyLight** `Grafik_SkyLight` (Real Time Capture).
- **Nebel** `Nebel_Atlantik`: Dichte 0.0012 (statt Default 0.02 = Sicht ~100 m),
  Start 150 m, zweite Schicht, Volumetric Fog an (400 m).
- **PostProcess** `Grafik_PostProcess` (unbound): Auto-Exposure Histogramm,
  Bias +0.35, Bloom 0.35/Threshold 1.2, Vignette 0.28, SSAO 0.65,
  Sättigung 1.08, Kontrast 1.05, Motion Blur/Lens Flare aus, TAA.
- **Materialien**: Import-Materialien sind MaterialInstanceConstants; alle 22
  `VertexFarben`/`Text_*`-Slots der Blender-Actors zeigen jetzt per Override auf
  Master `M_VertexFarben` (Roughness 0.72) bzw. `M_VertexFarben_Text` (0.55):
  VertexColor → BaseColor, Metallic 0, Specular 0.4, Two-Sided
  (`Scripts/grafik_fix.py`, Ergebnis `grafik_fix_ergebnis.txt`).
- **Dedupe**: Jeder Blender-Mesh stand doppelt im Level (48 Actors), 22 Duplikate
  entfernt. **Rotationen** korrigiert (UE-Python-Rotator ist roll,pitch,yaw):
  Sonne Pitch −47/Yaw 40, Spielerstart + Figuren Yaw −90.
- **Boden/Wasser**: `Grafik_Boden` (neutrale dunkle Fläche, Oberkante knapp unter
  tiefstem Mesh) und `Grafik_Wasser` (1,5 m darunter, glatt/blau, Lumen-Reflexion).
  Platzhalter, bis Gebäude/Terrain/Küstenlinie importiert sind – keine echte
  Straßen-/Geländeform.
- **Figuren**: 8 GLBs in `export/characters/` auf dem AX16 (player, pilgrim_m/f,
  local_m/f, fisher, elder, child; lokal gebaut, Füße bei 0, keine Armature)
  werden mit importiert und als Reihe nahe Spielerstart platziert
  (`Character_<name>_<teil>`). Erneut/allein: `Scripts/import_characters.py`.

## Im Editor prüfen (Lars)
1. Projekt öffnen, Level Fisterra lädt automatisch. Shader/DDC können beim
   ersten Öffnen auf dem N95 einige Minuten kompilieren (Distance Fields neu).
2. Play drücken: Start vor der World Family Bar, Blickrichtung, Helligkeit,
   Schatten der Fahrzeuge/Personen, Nebel in der Ferne, Wasserreflexion.
3. FPS ansehen (Konsole: `stat fps`). Falls zu langsam, in der Konsole testen:
   - `r.VolumetricFog 0`
   - `r.DynamicGlobalIlluminationMethod 0` (Lumen GI aus)
   - `r.ReflectionMethod 2` (Screen Space Reflections statt Lumen)
   - `sg.ShadowQuality 2`
   Dauerhaft dann in `Config/DefaultEngine.ini` bzw. PostProcess anpassen.
4. Bodenhöhe/Küstenverlauf stimmen noch nicht mit der Realität überein
   (Gebäude fehlen weiter, 170-MB-GLB nicht importiert).

## Erneut ausführen
```
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" ^
  C:\Users\Lars\GTAFisterraUE\GTAFisterra.uproject -run=pythonscript ^
  -script=C:\Users\Lars\GTAFisterraUE\Scripts\grafik_verbessern.py ^
  -unattended -nopause -nosplash
```
oder einfach `grafik.bat` im Projektordner.
