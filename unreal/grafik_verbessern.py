# GTA Fisterra - Grafik verbessern (headless, UnrealEditor-Cmd -run=pythonscript)
# Idempotent: vorhandene Grafik_*-Actors werden aktualisiert statt dupliziert.
# Schreibt Ergebnis nach C:\Users\Lars\GTAFisterraUE\grafik_ergebnis.txt
import unreal, os, glob, traceback

RESULT = r"C:\Users\Lars\GTAFisterraUE\grafik_ergebnis.txt"
CHAR_DIR = r"C:\Users\Lars\gta-fisterra-blender-browser\export\characters"
lines = []
def log(msg):
    lines.append(str(msg))
    unreal.log("[GRAFIK] " + str(msg))
    try:
        with open(RESULT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        pass

def _cls(obj):
    try:
        return obj.get_class().get_name()
    except Exception:
        return type(obj).__name__

def try_set(obj, prop, value):
    try:
        obj.set_editor_property(prop, value)
        log("  SET %s.%s = %s" % (_cls(obj), prop, value))
        return True
    except Exception as e:
        log("  SKIP %s.%s (%s)" % (_cls(obj), prop, str(e)[:120]))
        return False

def try_get(obj, prop, default=None):
    try:
        return obj.get_editor_property(prop)
    except Exception:
        return default

def comp(actor, cls_name):
    for c in actor.get_components_by_class(unreal.ActorComponent):
        if c.get_class().get_name() == cls_name:
            return c
    return None

try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    log("LOAD_LEVEL " + str(les.load_level("/Game/Maps/Fisterra")))
    actors = eas.get_all_level_actors()
    log("ACTOR_COUNT_VORHER %d" % len(actors))
    by_label = {}
    for a in actors:
        by_label.setdefault(a.get_actor_label(), []).append(a)
        loc = a.get_actor_location()
        extra = ""
        smc = comp(a, "StaticMeshComponent")
        if smc is not None:
            m = try_get(smc, "static_mesh")
            if m:
                b = m.get_bounds(); o = b.origin; e = b.box_extent
                extra = " mesh=%s bounds_o=(%.0f,%.0f,%.0f) ext=(%.0f,%.0f,%.0f)" % (
                    m.get_name(), o.x, o.y, o.z, e.x, e.y, e.z)
        log("ACTOR %s class=%s loc=(%.0f,%.0f,%.0f)%s" % (
            a.get_actor_label(), a.get_class().get_name(), loc.x, loc.y, loc.z, extra))

    # ---- Doppelte Blender-Actors entfernen (place_actors lief doppelt) ----
    seen = set(); removed = 0
    for a in list(actors):
        if not a.get_actor_label().startswith("Blender_"):
            continue
        smc0 = comp(a, "StaticMeshComponent")
        m0 = try_get(smc0, "static_mesh") if smc0 else None
        loc0 = a.get_actor_location()
        key = (a.get_actor_label(), m0.get_path_name() if m0 else "",
               round(loc0.x), round(loc0.y), round(loc0.z))
        if key in seen:
            eas.destroy_actor(a); removed += 1
        else:
            seen.add(key)
    if removed:
        actors = eas.get_all_level_actors()
        by_label = {}
        for a in actors:
            by_label.setdefault(a.get_actor_label(), []).append(a)
    log("DEDUPE entfernt=%d actors_jetzt=%d" % (removed, len(actors)))

    # ---- Union-Bounds der Blender-Meshes (fuer Boden/Wasser) ----
    minx = miny = minz = 1e18; maxx = maxy = maxz = -1e18; n_mesh = 0
    for a in actors:
        if not a.get_actor_label().startswith("Blender_"):
            continue
        smc = comp(a, "StaticMeshComponent")
        if smc is None:
            continue
        m = try_get(smc, "static_mesh")
        if not m:
            continue
        b = m.get_bounds(); o = b.origin; e = b.box_extent
        loc = a.get_actor_location()
        minx = min(minx, loc.x + o.x - e.x); maxx = max(maxx, loc.x + o.x + e.x)
        miny = min(miny, loc.y + o.y - e.y); maxy = max(maxy, loc.y + o.y + e.y)
        minz = min(minz, loc.z + o.z - e.z); maxz = max(maxz, loc.z + o.z + e.z)
        n_mesh += 1
        # Schatten/Mobilitaet aller importierten Meshes
        try_set(smc, "cast_shadow", True)
        try_set(smc, "mobility", unreal.ComponentMobility.STATIC)
    log("BOUNDS meshes=%d x[%.0f..%.0f] y[%.0f..%.0f] z[%.0f..%.0f]" % (n_mesh, minx, maxx, miny, maxy, minz, maxz))
    if n_mesh == 0:
        minx, miny, minz, maxx, maxy, maxz = -50000, -80000, 0, 50000, 20000, 3000

    # ---- Sonne ----
    sun = None
    for a in actors:
        if a.get_class().get_name() == "DirectionalLight":
            sun = a; break
    if sun is None:
        sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 80000), unreal.Rotator(0, -47, 40))
        sun.set_actor_label("Sonne_Fisterra")
    sun.set_actor_rotation(unreal.Rotator(0, -47, 40), False)
    sc = comp(sun, "DirectionalLightComponent")
    log("SONNE %s" % sun.get_actor_label())
    if sc:
        try_set(sc, "mobility", unreal.ComponentMobility.MOVABLE)
        try_set(sc, "intensity", 5.0)
        try_set(sc, "light_color", unreal.Color(255, 243, 224, 255))
        try_set(sc, "cast_shadows", True)
        try_set(sc, "atmosphere_sun_light", True)
        try_set(sc, "atmosphere_sun_light_index", 0)
        try_set(sc, "dynamic_shadow_distance_movable_light", 40000.0)
        try_set(sc, "dynamic_shadow_cascades", 4)
        try_set(sc, "cascade_distribution_exponent", 2.0)
        try_set(sc, "cascade_transition_fraction", 0.1)
        try_set(sc, "shadow_bias", 0.5)
        try_set(sc, "shadow_slope_bias", 0.5)
        try_set(sc, "contact_shadow_length", 0.05)
        try_set(sc, "light_source_angle", 1.2)
        try_set(sc, "shadow_resolution_scale", 1.0)

    # ---- SkyAtmosphere ----
    sky = None
    for a in actors:
        if a.get_class().get_name() == "SkyAtmosphere":
            sky = a; break
    if sky is None:
        sky = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
        sky.set_actor_label("Himmel")
    skc = comp(sky, "SkyAtmosphereComponent")
    log("HIMMEL %s" % sky.get_actor_label())
    if skc:
        try_set(skc, "rayleigh_scattering_scale", 1.0)
        try_set(skc, "mie_scattering_scale", 0.8)
        try_set(skc, "mie_anisotropy", 0.8)
        try_set(skc, "other_absorption_scale", 1.0)
        try_set(skc, "ground_albedo", unreal.Color(90, 100, 95, 255))
        try_set(skc, "aerial_perspective_view_distance_scale", 1.0)

    # ---- SkyLight (fehlte bisher) ----
    skylight = by_label.get("Grafik_SkyLight", [None])[0]
    if skylight is None:
        for a in actors:
            if a.get_class().get_name() == "SkyLight":
                skylight = a; break
    if skylight is None:
        skylight = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 5000))
        skylight.set_actor_label("Grafik_SkyLight")
    slc = comp(skylight, "SkyLightComponent")
    log("SKYLIGHT %s" % skylight.get_actor_label())
    if slc:
        try_set(slc, "mobility", unreal.ComponentMobility.MOVABLE)
        try_set(slc, "intensity", 1.0)
        try_set(slc, "real_time_capture", True)
        try_set(slc, "source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
        try_set(slc, "cast_shadows", False)
        try_set(slc, "lower_hemisphere_is_black", False)
        try_set(slc, "lower_hemisphere_color", unreal.LinearColor(0.06, 0.09, 0.12, 1.0))

    # ---- Nebel (Atlantik-Haze, km-Skala statt Default 0.02) ----
    fog = None
    for a in actors:
        if a.get_class().get_name() == "ExponentialHeightFog":
            fog = a; break
    if fog is None:
        fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
        fog.set_actor_label("Nebel_Atlantik")
    fc = comp(fog, "ExponentialHeightFogComponent")
    log("NEBEL %s vorher density=%s" % (fog.get_actor_label(), try_get(fc, "fog_density") if fc else None))
    if fc:
        try_set(fc, "fog_density", 0.0012)
        try_set(fc, "fog_height_falloff", 0.05)
        try_set(fc, "fog_max_opacity", 0.85)
        try_set(fc, "start_distance", 15000.0)
        try_set(fc, "fog_cutoff_distance", 0.0)
        for prop in ("fog_inscattering_luminance", "fog_inscattering_color"):
            if try_set(fc, prop, unreal.LinearColor(0.55, 0.65, 0.75, 1.0)):
                break
        for prop in ("directional_inscattering_luminance", "directional_inscattering_color"):
            if try_set(fc, prop, unreal.LinearColor(1.0, 0.9, 0.75, 1.0)):
                break
        try_set(fc, "directional_inscattering_exponent", 8.0)
        try_set(fc, "directional_inscattering_start_distance", 20000.0)
        try_set(fc, "second_fog_density", 0.0006)
        try_set(fc, "second_fog_height_falloff", 0.02)
        try_set(fc, "second_fog_height_offset", 2000.0)
        for prop in ("enable_volumetric_fog", "volumetric_fog"):
            if try_set(fc, prop, True):
                break
        try_set(fc, "volumetric_fog_scattering_distribution", 0.6)
        try_set(fc, "volumetric_fog_extinction_scale", 0.6)
        try_set(fc, "volumetric_fog_distance", 40000.0)

    # ---- PostProcessVolume (unbound) ----
    pp = by_label.get("Grafik_PostProcess", [None])[0]
    if pp is None:
        pp = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(-3800, -45600, 300))
        pp.set_actor_label("Grafik_PostProcess")
    try_set(pp, "unbound", True)
    try_set(pp, "priority", 10.0)
    try_set(pp, "blend_weight", 1.0)
    s = pp.get_editor_property("settings")
    def pps(prop, value):
        # Override-Flag + Wert setzen
        try_set(s, "override_" + prop, True)
        try_set(s, prop, value)
    log("POSTPROCESS %s" % pp.get_actor_label())
    pps("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN)
    pps("reflection_method", unreal.ReflectionMethod.LUMEN)
    pps("lumen_scene_lighting_quality", 1.0)
    pps("lumen_scene_detail", 1.0)
    pps("lumen_scene_view_distance", 120000.0)
    pps("lumen_final_gather_quality", 0.6)
    pps("lumen_max_trace_distance", 120000.0)
    pps("lumen_reflection_quality", 0.6)
    pps("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    pps("auto_exposure_bias", 0.35)
    pps("auto_exposure_min_brightness", -2.0)
    pps("auto_exposure_max_brightness", 3.0)
    pps("auto_exposure_speed_up", 2.0)
    pps("auto_exposure_speed_down", 2.0)
    pps("bloom_intensity", 0.35)
    pps("bloom_threshold", 1.2)
    pps("vignette_intensity", 0.28)
    pps("ambient_occlusion_intensity", 0.65)
    pps("ambient_occlusion_radius", 120.0)
    pps("ambient_occlusion_quality", 80.0)
    pps("color_saturation", unreal.Vector4(1.08, 1.08, 1.08, 1.0))
    pps("color_contrast", unreal.Vector4(1.05, 1.05, 1.05, 1.0))
    pps("indirect_lighting_intensity", 1.1)
    pps("motion_blur_amount", 0.0)
    pps("lens_flare_intensity", 0.0)
    pp.set_editor_property("settings", s)

    # ---- Materialien: Vertexfarben sicher nutzen ----
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    mel = unreal.MaterialEditingLibrary
    for ad in ar.get_assets_by_path("/Game/Fisterra", recursive=True):
        cls = str(ad.asset_class_path.asset_name)
        if cls == "StaticMesh":
            m = ad.get_asset()
            try_set(m, "generate_mesh_distance_field", True)
            continue
        if cls != "Material":
            continue
        mat = ad.get_asset()
        name = str(ad.asset_name)
        try:
            exprs = mel.get_material_expressions(mat)
            names = [e.get_class().get_name() for e in exprs]
        except Exception as e:
            names = ["ERR"]
        log("MATERIAL %s exprs=%s" % (ad.package_name, names))
        try_set(mat, "two_sided", True)
        simple = all(n in ("MaterialExpressionVertexColor", "MaterialExpressionConstant",
                           "MaterialExpressionConstant3Vector", "MaterialExpressionMultiply")
                     for n in names)
        if simple and ("VertexFarben" in name or name.startswith("Text_")):
            # Graph deterministisch neu: VertexColor -> BaseColor, feste Roughness/Specular
            mel.delete_all_material_expressions(mat)
            vc = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -400, 0)
            mel.connect_material_property(vc, "", unreal.MaterialProperty.MP_BASE_COLOR)
            rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
            rough.set_editor_property("r", 0.55 if name.startswith("Text_") else 0.72)
            mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
            metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 320)
            metal.set_editor_property("r", 0.0)
            mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
            spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 440)
            spec.set_editor_property("r", 0.4)
            mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
            mel.layout_material_expressions(mat)
            mel.recompile_material(mat)
            log("  MATERIAL_NEU %s (VertexColor->BaseColor)" % name)
        else:
            log("  MATERIAL_UNVERAENDERT %s (komplexer Graph)" % name)

    # ---- Boden + Wasser (fehlten; neutrale Flaechen statt Void) ----
    def make_material(asset_name, color, roughness, specular):
        path = "/Game/Fisterra/Materialien"
        full = path + "/" + asset_name
        mat = unreal.load_asset(full)
        if mat is None:
            mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                asset_name, path, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(mat)
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -400, 0)
        c.set_editor_property("constant", color)
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
        r.set_editor_property("r", roughness)
        mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        sp = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 320)
        sp.set_editor_property("r", specular)
        mel.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
        mel.layout_material_expressions(mat)
        mel.recompile_material(mat)
        log("MATERIAL_ERSTELLT %s" % full)
        return mat

    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    # Gesamt-Bounds umfassen Kapstrasse/Meer (4x7 km): Boden nur Ortskern
    # 1.5 km um (0,-150 m), Wasser gross darunter/darum.
    cx = 0.0; cy = -15000.0
    sx = 150000.0; sy = 150000.0
    ground_top = max(min(minz - 5.0, 0.0), -60.0)
    log("BODEN top=%.0f center=(%.0f,%.0f) size=(%.0f,%.0f)" % (ground_top, cx, cy, sx * 1.6, sy * 1.6))

    def place_plane(label, mat, top_z, size_factor):
        a = by_label.get(label, [None])[0]
        if a is None:
            a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(cx, cy, top_z - 50))
            a.set_actor_label(label)
        a.set_actor_location(unreal.Vector(cx, cy, top_z - 50), False, False)
        a.set_actor_scale3d(unreal.Vector(sx * size_factor / 100.0, sy * size_factor / 100.0, 1.0))
        smc = comp(a, "StaticMeshComponent")
        if smc:
            smc.set_static_mesh(cube)
            smc.set_material(0, mat)
            try_set(smc, "mobility", unreal.ComponentMobility.STATIC)
            try_set(smc, "cast_shadow", False)
        log("PLANE %s top=%.0f" % (label, top_z))
        return a

    boden_mat = make_material("M_Boden", unreal.LinearColor(0.10, 0.11, 0.10, 1.0), 0.95, 0.25)
    wasser_mat = make_material("M_Wasser", unreal.LinearColor(0.012, 0.07, 0.11, 1.0), 0.07, 1.0)
    place_plane("Grafik_Boden", boden_mat, ground_top, 1.0)
    place_plane("Grafik_Wasser", wasser_mat, ground_top - 150.0, 6.0)

    # ---- Figuren-GLBs, falls vorhanden ----
    char_files = sorted(glob.glob(os.path.join(CHAR_DIR, "*.glb")))
    log("CHARACTERS_DIR %s glbs=%d %s" % (CHAR_DIR, len(char_files), [os.path.basename(f) for f in char_files]))
    for ci, path in enumerate(char_files):
        name = os.path.splitext(os.path.basename(path))[0]
        task = unreal.AssetImportTask()
        task.filename = path
        task.destination_path = "/Game/Fisterra/Characters/" + name
        task.destination_name = name
        task.automated = True; task.replace_existing = True; task.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        log("CHAR_IMPORT %s -> %s" % (name, task.imported_object_paths))
        # Figuren sind lokal (Fuesse bei 0, keine Weltkoordinaten): Reihe nahe
        # Spielerstart vor der World Family Bar, 2.5 m Abstand, Blick -Y.
        base = unreal.Vector(-3200 + ci * 250, -45600, 0)
        for obj_path in task.imported_object_paths:
            asset = unreal.load_asset(obj_path)
            label = "Character_%s_%s" % (name, asset.get_name()) if asset else "Character_" + name
            if label in by_label:
                continue
            if isinstance(asset, unreal.StaticMesh):
                a = eas.spawn_actor_from_class(unreal.StaticMeshActor, base, unreal.Rotator(0, 0, -90))
                smc = comp(a, "StaticMeshComponent")
                smc.set_static_mesh(asset)
                try_set(smc, "cast_shadow", True)
                try_set(smc, "mobility", unreal.ComponentMobility.MOVABLE)
                b = asset.get_bounds()
                log("CHAR_ACTOR %s bounds_o=(%.0f,%.0f,%.0f) ext=(%.0f,%.0f,%.0f)" % (
                    label, b.origin.x, b.origin.y, b.origin.z,
                    b.box_extent.x, b.box_extent.y, b.box_extent.z))
                a.set_actor_label(label); by_label[label] = [a]
            elif isinstance(asset, unreal.SkeletalMesh):
                a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, base, unreal.Rotator(0, 0, -90))
                skc2 = comp(a, "SkeletalMeshComponent")
                if skc2:
                    try_set(skc2, "skeletal_mesh_asset", asset)
                    try_set(skc2, "cast_shadow", True)
                a.set_actor_label(label); by_label[label] = [a]

    # ---- Speichern + Verifizieren (Level neu laden) ----
    log("SAVE_LEVEL " + str(les.save_current_level()))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("RELOAD " + str(les.load_level("/Game/Maps/Fisterra")))
    actors2 = eas.get_all_level_actors()
    log("ACTOR_COUNT_NACHHER %d" % len(actors2))
    for a in actors2:
        lbl = a.get_actor_label()
        if lbl.startswith("Grafik_") or a.get_class().get_name() in (
                "DirectionalLight", "SkyAtmosphere", "ExponentialHeightFog", "SkyLight", "PostProcessVolume", "PlayerStart"):
            loc = a.get_actor_location()
            log("VERIFY %s class=%s loc=(%.0f,%.0f,%.0f)" % (lbl, a.get_class().get_name(), loc.x, loc.y, loc.z))
            if a.get_class().get_name() == "PostProcessVolume":
                s2 = a.get_editor_property("settings")
                log("VERIFY_PP lumen_gi=%s reflection=%s exposure_bias=%s bloom=%s vignette=%s unbound=%s" % (
                    try_get(s2, "dynamic_global_illumination_method"), try_get(s2, "reflection_method"),
                    try_get(s2, "auto_exposure_bias"), try_get(s2, "bloom_intensity"),
                    try_get(s2, "vignette_intensity"), try_get(a, "unbound")))
            if a.get_class().get_name() == "DirectionalLight":
                c2 = comp(a, "DirectionalLightComponent")
                log("VERIFY_SONNE intensity=%s rot=%s shadow_dist=%s cascades=%s" % (
                    try_get(c2, "intensity"), a.get_actor_rotation(),
                    try_get(c2, "dynamic_shadow_distance_movable_light"),
                    try_get(c2, "dynamic_shadow_cascades")))
    log("GRAFIK_FERTIG OK")
except Exception:
    log("GRAFIK_FEHLER\n" + traceback.format_exc())
    raise
