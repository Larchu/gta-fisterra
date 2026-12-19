import unreal
les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Maps/Fisterra")
eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ar=unreal.AssetRegistryHelpers.get_asset_registry()
assets=ar.get_assets_by_path("/Game/Fisterra", recursive=True)
n=0
for ad in assets:
    if str(ad.asset_class_path.asset_name)!="StaticMesh": continue
    mesh=ad.get_asset()
    actor=eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0,0,0), unreal.Rotator(0,0,0))
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.set_actor_label("Blender_"+str(ad.asset_name))
    n+=1
    unreal.log("PLATZIERT "+str(ad.package_name))
unreal.log("ACTORS_GESAMT "+str(n))
les.save_current_level()
