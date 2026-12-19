import unreal, os
SRC=r"C:\Users\Lars\gta-fisterra-blender-browser\export"
FILES=["fahrzeuge","boote","personen","tiere","markierungen","laternen",
"innenraum_worldfamilybar","innenraum_pubtitanic","innenraum_etelpan","innenraum_ocentolo",
"innenraum_agaleria","innenraum_barocanario","innenraum_mercado","innenraum_lonja"]
# Level anlegen
les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.new_level("/Game/Maps/Fisterra")
eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
# Sonne + Himmel + Spielerstart vor World Family Bar (Spiel: x=-38 m Ost, z=-456 m Sued -> UE cm)
sun=eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0,0,80000), unreal.Rotator(-50,35,0))
sun.set_actor_label("Sonne_Fisterra")
try:
    sky=eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0,0,0))
    sky.set_actor_label("Himmel")
    fog=eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0,0,0))
    fog.set_actor_label("Nebel_Atlantik")
except Exception as e:
    unreal.log_warning(str(e))
ps=eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-3800,-45600,220), unreal.Rotator(0,-90,0))
ps.set_actor_label("Spielerstart_WorldFamilyBar")
# GLBs importieren und als Actors platzieren (Koordinaten bereits echt, Ursprung 42.9073,-9.2631)
for name in FILES:
    path=os.path.join(SRC,name+".glb")
    if not os.path.exists(path):
        unreal.log_warning("FEHLT "+path); continue
    task=unreal.AssetImportTask()
    task.filename=path; task.destination_path="/Game/Fisterra"; task.destination_name=name
    task.automated=True; task.replace_existing=True; task.save=True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    unreal.log("IMPORT "+name+" -> "+str(task.imported_object_paths))
    for obj_path in task.imported_object_paths:
        asset=unreal.load_asset(obj_path)
        if isinstance(asset, unreal.StaticMesh):
            actor=eas.spawn_actor_from_object(asset, unreal.Vector(0,0,0), unreal.Rotator(0,0,0))
            if actor: actor.set_actor_label("Blender_"+name)
les.save_current_level()
unreal.log("FISTERRA_UE_FERTIG")
