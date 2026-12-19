# Blender-Detail-Szene Fisterra (19.12.2026)

`build_fisterra_detail.py` baut in Blender die komplette Detail-Szene
`fisterra-komplett.blend` (79 MB, 507 Objekte, ca. 1,54 Mio. Polygone, 9 Szenen).

## Inhalt
- 1.727 Kataster-Gebäude / 4.563 Teile an echten Positionen, Dachmosaik aus
  24.659 PNOA-Luftbildzellen (IGN, CC BY 4.0) als Vertexfarben
- Prozedurale Fassaden: Fenster, Türen, Rahmen, Fensterläden, Balkone, Gesimse,
  Schornsteine, Antennen, Solarpaneele; Leuchtturm
- Straßen/Wege (OSM, 93 km), Mittelstreifen, Zebrastreifen, Mauern/Hecken,
  Strände, Küste, Piers, Bodenmosaik, Vegetation (6.012 Bäume, 3.996 Büsche)
- Fahrzeuge (Autos, Wohnmobile am Stellplatz, Bus am Busbahnhof), 30 Boote im
  Hafen, Personen (Pilger, Einheimische, Fischer), Tiere (Katzen, Hunde, Möwen),
  Straßenlaternen
- Innenräume als eigene Collections/Szenen (Rekonstruktion nach öffentlichen
  Beschreibungen, keine vermessenen Pläne): World Family Bar, Pub Titanic,
  Etel&Pan, O Centolo, A Galería, Bar O Canario, Mercado, Lonja

## Ehrliche Grenzen
Google-Satelliten-/Street-View-Bilder wurden aus Lizenzgründen nicht kopiert;
Basis sind PNOA, Kataster und OSM. Gebäudehöhen sind geschätzt
(Stockwerke × 3 m), Fassaden und Innenräume sind Annäherungen/Rekonstruktionen,
Gelände ist flach. Koordinaten: Ursprung 42.9073,-9.2631, 1 Einheit = 1 m.

## GLB-Exporte
15 GLBs (Fahrzeuge, Boote, Personen, Tiere, Markierungen, Laternen, Dachmosaik,
8 Innenräume) werden im Browser-Spiel GTA Fisterra an echten Positionen geladen.
Binäre GLBs lassen sich über den GitHub-Connector nicht pushen (nur UTF-8);
sie liegen lokal im Blender-Paket und im Space.

## Korrektur 2026-12-20

- Gebäude stehen nicht mehr auf der Straße: Die Lokal-Schalen wurden auf die
  Grundrisse zurückgesetzt, der Asphalt endet jetzt an den Fassaden.
- Die Innenraum-Kamera bleibt im Raum und unter der Decke.

Hinweis: Binäre GLBs und der 39-MB-Build sind über den GitHub-Connector nicht
pushbar (nur Text/UTF-8); hier steht nur dieser Korrektur-Hinweis.
