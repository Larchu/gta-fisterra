# Fix-Lauf: Rotator-Reihenfolge (roll,pitch,yaw) + Vertexfarben-Mastermaterial
import unreal, traceback
RESULT=r"C:\Users\Lars\GTAFisterraUE\grafik_fix_ergebnis.txt"
lines=[]
def log(m):
    lines.append(str(m)); unreal.log("[FIX] "+str(m))
    open(RESULT,"w",encoding="utf-8").write("\n".join(lines)+"\n")
try:
    les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    log("LOAD "+str(les.load_level("/Game/Maps/Fisterra")))
    actors=eas.get_all_level_actors()
    log("ACTORS %d"%len(actors))
    # Master-Materialien Vertexfarben
    mel=unreal.MaterialEditingLibrary
    def master(name, rough):
        path="/Game/Fisterra/Materialien"; full=path+"/"+name
        mat=unreal.load_asset(full)
        if mat is None:
            mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,path,unreal.Material,unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(mat)
        vc=mel.create_material_expression(mat,unreal.MaterialExpressionVertexColor,-400,0)
        mel.connect_material_property(vc,"",unreal.MaterialProperty.MP_BASE_COLOR)
        r=mel.create_material_expression(mat,unreal.MaterialExpressionConstant,-400,200)
        r.set_editor_property("r",rough)
        mel.connect_material_property(r,"",unreal.MaterialProperty.MP_ROUGHNESS)
        mt=mel.create_material_expression(mat,unreal.MaterialExpressionConstant,-400,320)
        mt.set_editor_property("r",0.0)
        mel.connect_material_property(mt,"",unreal.MaterialProperty.MP_METALLIC)
        sp=mel.create_material_expression(mat,unreal.MaterialExpressionConstant,-400,440)
        sp.set_editor_property("r",0.4)
        mel.connect_material_property(sp,"",unreal.MaterialProperty.MP_SPECULAR)
        mat.set_editor_property("two_sided",True)
        mel.layout_material_expressions(mat); mel.recompile_material(mat)
        log("MASTER %s rough=%.2f"%(full,rough))
        return mat
    m_vc=master("M_VertexFarben",0.72)
    m_text=master("M_VertexFarben_Text",0.55)
    n_rot=0; n_mat=0
    for a in actors:
        lbl=a.get_actor_label(); cls=a.get_class().get_name()
        if cls=="DirectionalLight":
            a.set_actor_rotation(unreal.Rotator(0,-47,40),False); n_rot+=1
            log("SONNE_ROT %s"%a.get_actor_rotation())
        elif cls=="PlayerStart":
            a.set_actor_rotation(unreal.Rotator(0,0,-90),False); n_rot+=1
            log("PLAYERSTART_ROT %s"%a.get_actor_rotation())
        elif lbl.startswith("Character_"):
            a.set_actor_rotation(unreal.Rotator(0,0,-90),False); n_rot+=1
        elif lbl.startswith("Blender_"):
            for c in a.get_components_by_class(unreal.ActorComponent):
                if c.get_class().get_name()!="StaticMeshComponent": continue
                mesh=c.get_editor_property("static_mesh")
                if not mesh: continue
                for i,sm in enumerate(mesh.get_editor_property("static_materials")):
                    mi=sm.get_editor_property("material_interface")
                    mname=mi.get_name() if mi else ""
                    log("SLOT %s[%d] %s class=%s"%(lbl,i,mname,mi.get_class().get_name() if mi else "-"))
                    if "VertexFarben" in mname:
                        c.set_material(i,m_vc); n_mat+=1
                    elif mname.startswith("Text_"):
                        c.set_material(i,m_text); n_mat+=1
    log("ROT_GEFIXT %d MATERIAL_SLOTS %d"%(n_rot,n_mat))
    log("SAVE "+str(les.save_current_level()))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
    log("RELOAD "+str(les.load_level("/Game/Maps/Fisterra")))
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() in ("DirectionalLight","PlayerStart") or a.get_actor_label()=="Character_player_torso":
            log("VERIFY %s rot=%s loc=%s"%(a.get_actor_label(),a.get_actor_rotation(),a.get_actor_location()))
    log("ACTORS_NACHHER %d"%len(eas.get_all_level_actors()))
    log("FIX_FERTIG OK")
except Exception:
    log("FIX_FEHLER\n"+traceback.format_exc()); raise
