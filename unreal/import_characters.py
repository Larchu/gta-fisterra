# GTA Fisterra - Figuren-GLBs importieren (headless)
# Erwartet GLBs in C:\Users\Lars\gta-fisterra-blender-browser\export\characters\
# (Workspace: workspace/gta-fisterra-blender-browser/export/characters/)
# Figuren sind lokal gebaut (Fuesse bei y=0, keine Armature, Manifest im
# characters-Ordner). Platzierung: Reihe nahe Spielerstart vor der
# World Family Bar (-3200 + i*250, -45600, 0), Blick -Y.
# Aufruf: UnrealEditor-Cmd GTAFisterra.uproject -run=pythonscript
#         -script=...\Scripts\import_characters.py -unattended -nopause -nosplash
import unreal, os, glob

CHAR_DIR = r"C:\Users\Lars\gta-fisterra-blender-browser\export\characters"

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les.load_level("/Game/Maps/Fisterra")
labels = set(a.get_actor_label() for a in eas.get_all_level_actors())

files = sorted(glob.glob(os.path.join(CHAR_DIR, "*.glb")))
unreal.log("[CHAR] %d GLBs in %s" % (len(files), CHAR_DIR))
for ci, path in enumerate(files):
    name = os.path.splitext(os.path.basename(path))[0]
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = "/Game/Fisterra/Characters/" + name
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    unreal.log("[CHAR] IMPORT %s -> %s" % (name, task.imported_object_paths))
    for obj_path in task.imported_object_paths:
        asset = unreal.load_asset(obj_path)
        label = "Character_%s_%s" % (name, asset.get_name()) if asset else "Character_" + name
        if label in labels:
            continue
        actor = None
        if isinstance(asset, unreal.StaticMesh):
            actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(-3200 + ci * 250, -45600, 0), unreal.Rotator(0, 0, -90))
            for c in actor.get_components_by_class(unreal.ActorComponent):
                if c.get_class().get_name() == "StaticMeshComponent":
                    c.set_static_mesh(asset)
                    c.set_editor_property("cast_shadow", True)
        elif isinstance(asset, unreal.SkeletalMesh):
            actor = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(-3200 + ci * 250, -45600, 0), unreal.Rotator(0, 0, -90))
            for c in actor.get_components_by_class(unreal.ActorComponent):
                if c.get_class().get_name() == "SkeletalMeshComponent":
                    try:
                        c.set_editor_property("skeletal_mesh_asset", asset)
                    except Exception as e:
                        unreal.log_warning("[CHAR] skeletal_mesh_asset: " + str(e))
                    c.set_editor_property("cast_shadow", True)
        if actor:
            actor.set_actor_label(label)
            labels.add(label)
            unreal.log("[CHAR] PLATZIERT " + label)

les.save_current_level()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log("[CHAR] FERTIG")
