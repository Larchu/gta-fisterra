# GitHub-Push-Status GTA Fisterra — 2026-12-20

Nur Textdateien wurden über den GitHub-Connector (push_files) gepusht.
Binäre Dateien kann der Connector nicht übertragen; sie liegen lokal
bzw. auf dem AX16 und sind hier ehrlich als NICHT gepusht dokumentiert.

## Gepusht (Text)
- blender/scripts/build_characters.py (Blender-Figuren, prozedural)
- blender/export/characters/manifest.json (Figuren-Manifest)
- docs/streetview-abgleich.md (Street-View-Referenz-Abgleich, Vorbereitung)
- unreal/README_GRAFIK.md
- unreal/grafik_fix.py
- unreal/grafik_verbessern.py
- unreal/import_characters.py
- docs/github-push-status-2026-12-20.md (diese Datei)

Bereits vorher im Repo: unreal/import_fisterra.py, unreal/place_actors.py,
blender/build_fisterra_detail.py, blender/README.md.

## NICHT gepusht (binär, Connector-Grenze)
- blender/export/characters/*.glb (player, pilgrim_m, pilgrim_f, fisher,
  local_m, local_f, elder, child) und preview_front.png / preview_back.png
- Alle weiteren GLB-Assets (Gebäude, Innenräume, Fahrzeuge, Boote,
  Dachmosaik, Laternen usw.)
- Spiel-Build (index.html-Großdatei / Browser-Build) in diesem Push
- Blender-Szene fisterra-komplett.blend und Unreal-Projektdateien (AX16)

Diese Dateien müssen bei Bedarf per lokalem Git / Git LFS von Lars' PC
oder dem AX16 gepusht werden. Kein 1:1-/AAA-Anspruch; Gerätetest offen.
