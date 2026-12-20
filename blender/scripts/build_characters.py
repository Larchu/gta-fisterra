"""Detailed procedural characters for GTA Fisterra (Blender -> GLB).

Run headless, for example:
    blender --background --factory-startup --python scripts/build_characters.py

Output: export/characters/<name>.glb  (player, pilgrim_m, pilgrim_f,
local_m, local_f, fisher, child, elder) plus manifest.json.

Design notes
------------
* Everything is procedural geometry + flat Principled materials.
  No external textures, no copied/third-party assets.
* Blender Z is up, the character faces -Y in Blender, which the glTF
  exporter turns into Y-up facing +Z in the GLB (Three.js friendly:
  rotation.y = atan2(dx, dz) faces the movement direction).
* No armature / skinning weights. Instead every joint is a separate
  object whose origin (pivot) sits exactly on the joint:
      root -> pelvis -> torso -> head
                             -> armL_upper -> armL_lower -> handL
                             -> armR_upper -> armR_lower -> handR
                  pelvis -> legL_upper -> legL_lower -> footL
                  pelvis -> legR_upper -> legR_lower -> footR
  Accessories (backpack, poleL/R, cane, handbag) are extra child
  objects. The game can animate procedurally: limb swing is
  rotation.x on arm*_upper / leg*_upper, elbow/knee bend rotation.x
  on arm*_lower / leg*_lower, head turn rotation.y, nod rotation.x
  (all in GLB space). Rest pose: arms hang down, slight A-stance,
  elbows slightly bent, feet on z=0.
* Target < 8000 triangles per character.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("CHAR_OUT", ROOT / "export" / "characters"))

MATS: dict = {}


# ---------------------------------------------------------------------------
# Materials / small helpers
# ---------------------------------------------------------------------------

def srgb(hexcol: str):
    hexcol = hexcol.lstrip("#")
    vals = [int(hexcol[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                 for v in vals) + (1.0,)


def mat(name: str, hexcol: str, rough: float = 0.85, metal: float = 0.0):
    key = (name, hexcol, rough, metal)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = srgb(hexcol)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb(hexcol)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
    MATS[key] = m
    return m


def deselect():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def finish(obj, material, smooth=True):
    if material is not None:
        obj.data.materials.append(material)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


def apply_scale(obj):
    deselect()
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def apply_modifiers(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(evaluated)
    old = obj.data
    obj.data = mesh
    obj.modifiers.clear()
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


# ---------------------------------------------------------------------------
# Primitive part builders (all return mesh objects in world coordinates)
# ---------------------------------------------------------------------------

def ellipsoid(center, radii, material, seg=16, rings=12, rot=(0, 0, 0)):
    seg, rings = min(seg, 9), min(rings, 7)
    if max(radii) < 0.05:
        seg, rings = min(seg, 9), min(rings, 6)
    if max(radii) < 0.02:
        seg, rings = min(seg, 7), min(rings, 5)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=seg, ring_count=rings, radius=1.0, location=center, rotation=rot)
    obj = bpy.context.object
    obj.scale = radii
    apply_scale(obj)
    return finish(obj, material)


def box(center, size, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center, rotation=rot)
    obj = bpy.context.object
    obj.scale = size
    apply_scale(obj)
    return finish(obj, material, smooth=False)


def tube(p1, p2, r1, r2, material, seg=12):
    """Tapered cylinder/cone from p1 (radius r1) to p2 (radius r2)."""
    seg = min(seg, 8)
    a, b = Vector(p1), Vector(p2)
    delta = b - a
    bpy.ops.mesh.primitive_cone_add(
        vertices=seg, radius1=r1, radius2=r2, depth=delta.length,
        location=(a + b) / 2)
    obj = bpy.context.object
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(
        delta.normalized())
    return finish(obj, material)


def capsule(p1, p2, r, material, seg=10):
    seg = min(seg, 6)
    return [tube(p1, p2, r, r, material, seg=seg),
            ellipsoid(p2, (r, r, r), material, seg=seg, rings=max(5, seg - 2))]


def torus(center, major, minor, material, rot=(0, 0, 0), scale=(1, 1, 1),
          major_seg=22, minor_seg=8):
    major_seg, minor_seg = min(major_seg, 11), min(minor_seg, 5)
    if major < 0.05:
        major_seg, minor_seg = min(major_seg, 10), min(minor_seg, 4)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=major_seg, minor_segments=minor_seg,
        major_radius=major, minor_radius=minor, location=center, rotation=rot)
    obj = bpy.context.object
    obj.scale = scale
    apply_scale(obj)
    return finish(obj, material)


def lathe(profile, material, seg=20, matrix=None, caps=True, solidify=0.0):
    """Elliptical lathe around Z. profile = [(rx, ry, z), ...] bottom->top."""
    seg = min(seg, 13)
    verts, faces = [], []
    for rx, ry, z in profile:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append((rx * math.cos(a), ry * math.sin(a), z))
    rings = len(profile)
    for i in range(rings - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j2,
                          (i + 1) * seg + j2, (i + 1) * seg + j))
    if caps:
        if profile[0][0] > 0.004:
            c = len(verts)
            verts.append((0, 0, profile[0][2] - 0.004))
            for j in range(seg):
                faces.append((c, (j + 1) % seg, j))
        if profile[-1][0] > 0.004:
            c = len(verts)
            base = (rings - 1) * seg
            verts.append((0, 0, profile[-1][2] + 0.004))
            for j in range(seg):
                faces.append((c, base + j, base + (j + 1) % seg))
    if matrix is not None:
        verts = [tuple(matrix @ Vector(v)) for v in verts]
    mesh = bpy.data.meshes.new("lathe")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("lathe", mesh)
    bpy.context.collection.objects.link(obj)
    if solidify > 0:
        mod = obj.modifiers.new("Thickness", "SOLIDIFY")
        mod.thickness = solidify
        mod.offset = 0.0
        apply_modifiers(obj)
    return finish(obj, material)


def limb_between(p_a, p_b, r_a, r_b, material, seg=16, ry_scale=0.92):
    """Rounded, tapered limb segment from joint p_a to joint p_b.

    Dome caps extend a little past both joints so bends do not open gaps.
    """
    seg = min(seg, 9)
    a, b = Vector(p_a), Vector(p_b)
    length = (b - a).length
    r_mid = (r_a + r_b) / 2 * 1.04
    prof = [
        (0.001, 0.001, r_a * 0.85),
        (r_a * 0.62, r_a * 0.62 * ry_scale, r_a * 0.62),
        (r_a * 0.94, r_a * 0.94 * ry_scale, r_a * 0.22),
        (r_a, r_a * ry_scale, 0.0),
        (r_mid, r_mid * ry_scale, -length * 0.45),
        (r_b, r_b * ry_scale, -length),
        (r_b * 0.94, r_b * 0.94 * ry_scale, -length - r_b * 0.25),
        (r_b * 0.60, r_b * 0.60 * ry_scale, -length - r_b * 0.62),
        (0.001, 0.001, -length - r_b * 0.85),
    ]
    # lathe() wants bottom->top; our profile runs top->bottom along -Z,
    # so reverse it (z ascending) to keep outward winding.
    prof = list(reversed(prof))
    quat = Vector((0, 0, -1)).rotation_difference((b - a).normalized())
    matrix = Matrix.Translation(a) @ quat.to_matrix().to_4x4()
    return lathe(prof, material, seg=seg, matrix=matrix, caps=False)


def superellipsoid(center, radii, material, exponent=0.55, seg=16, rings=12):
    """Rounded-box shape (backpacks, bags)."""
    seg, rings = min(seg, 10), min(rings, 7)
    if max(radii) < 0.17:
        seg, rings = min(seg, 9), min(rings, 7)
    def sp(v, e):
        return math.copysign(abs(v) ** e, v) if v != 0 else 0.0

    verts, faces = [], []
    for i in range(rings + 1):
        phi = -math.pi / 2 + math.pi * i / rings
        for j in range(seg):
            theta = 2 * math.pi * j / seg
            verts.append((
                center[0] + radii[0] * sp(math.cos(phi), exponent)
                * sp(math.cos(theta), exponent),
                center[1] + radii[1] * sp(math.cos(phi), exponent)
                * sp(math.sin(theta), exponent),
                center[2] + radii[2] * sp(math.sin(phi), exponent),
            ))
    for i in range(rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j2,
                          (i + 1) * seg + j2, (i + 1) * seg + j))
    mesh = bpy.data.meshes.new("superellipsoid")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("superellipsoid", mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, material)


def shell_sphere(center, radii, material, delete_test, seg=20, rings=14,
                 solidify=0.005):
    """Sphere with some verts removed (hair caps, hat crowns)."""
    seg, rings = min(seg, 12), min(rings, 8)
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=seg, ring_count=rings, radius=1.0, location=center)
    obj = bpy.context.object
    obj.scale = radii
    apply_scale(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    doomed = [v for v in bm.verts if delete_test(v.co)]
    if doomed:
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    if solidify > 0:
        mod = obj.modifiers.new("Thickness", "SOLIDIFY")
        mod.thickness = solidify
        mod.offset = 0.0
        apply_modifiers(obj)
    return finish(obj, material)


def merge(parts, name, pivot):
    """Join part objects into one named object with origin at pivot."""
    flat = []
    for p in parts:
        if isinstance(p, (list, tuple)):
            flat.extend(p)
        elif p is not None:
            flat.append(p)
    deselect()
    for o in flat:
        o.select_set(True)
    bpy.context.view_layer.objects.active = flat[0]
    if len(flat) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    obj.data.name = name + "Mesh"
    bpy.context.scene.cursor.location = pivot
    deselect()
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    deselect()
    return obj


def parent_to(obj, parent):
    bpy.context.view_layer.update()
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()


def triangle_count(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    total = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            total += len(mesh.loop_triangles)
        finally:
            evaluated.to_mesh_clear()
    return total


# ---------------------------------------------------------------------------
# Body part builders. Front of the character is -Y in Blender.
# ---------------------------------------------------------------------------

def build_head(P, spec, origin):
    """Head + face + hair/hat merged into one object, pivot at neck."""
    ox, oy, oz = origin
    skin = mat("Skin_" + spec["name"], spec["skin"], 0.62)
    hair_m = mat("Hair_" + spec["name"], spec["hair_color"], 0.9)
    rx, ry, hh = P["head_rx"], P["head_ry"], P["head_h"]
    chin = P["chin_dz"]  # chin height above neck pivot
    parts = []

    # Neck (extends below pivot so head rotation stays connected)
    parts.append(tube((ox, oy + 0.004, oz - 0.075),
                      (ox, oy, oz + chin + hh * 0.16),
                      P["neck_r"], P["neck_r"] * 0.92, skin, seg=14))
    # Skull / face lathe: chin -> jaw -> cheek -> temple -> crown
    ring_spec = [(0.40, 0.44, 0.0), (0.76, 0.76, 0.15), (0.95, 0.94, 0.37),
                 (1.0, 1.0, 0.58), (0.94, 0.96, 0.78), (0.72, 0.78, 0.93),
                 (0.38, 0.45, 1.0), (0.02, 0.02, 1.045)]
    profile = [(rx * a, ry * b, oz + chin + hh * t) for a, b, t in ring_spec]
    parts.append(lathe(profile, skin, seg=22,
                       matrix=Matrix.Translation((ox, oy, 0))))

    eye_z = oz + chin + hh * 0.52
    brow_z = oz + chin + hh * 0.63
    nose_z = oz + chin + hh * 0.38
    mouth_z = oz + chin + hh * 0.17
    eye_x = rx * 0.44
    white = mat("EyeWhite", "f4f1ea", 0.35)
    iris = mat("Iris_" + spec["name"], spec.get("eye_color", "4a3220"), 0.3)
    pupil = mat("Pupil", "14100c", 0.3)
    for s in (1, -1):
        parts.append(ellipsoid((ox + s * eye_x, oy - ry * 0.86, eye_z),
                               (0.0165, 0.010, 0.0125), white, seg=12, rings=9))
        parts.append(ellipsoid((ox + s * eye_x, oy - ry * 0.86 - 0.0075, eye_z),
                               (0.0078, 0.005, 0.0078), iris, seg=10, rings=8))
        parts.append(ellipsoid((ox + s * eye_x, oy - ry * 0.86 - 0.011, eye_z),
                               (0.0034, 0.003, 0.0034), pupil, seg=8, rings=6))
        # Eyebrow
        parts.append(box((ox + s * eye_x, oy - ry * 0.90, brow_z),
                         (0.036, 0.009, 0.008), hair_m,
                         rot=(0, 0, s * -0.10)))
        # Ear
        parts.append(ellipsoid((ox + s * (rx + 0.001), oy + 0.004,
                                oz + chin + hh * 0.46),
                               (0.011, 0.019, 0.027), skin, seg=10, rings=8))
    # Nose: bridge + tip
    parts.append(ellipsoid((ox, oy - ry * 0.96, nose_z + hh * 0.05),
                           (0.013, 0.018, 0.030), skin, seg=10, rings=8))
    parts.append(ellipsoid((ox, oy - ry - 0.008, nose_z),
                           (0.015, 0.013, 0.013), skin, seg=10, rings=8))
    # Mouth (flattened torus, half embedded -> lip oval)
    beard = spec.get("beard")
    mouth_y = oy - ry * (1.04 if beard else 0.88)
    lip = mat("Lips_" + spec["name"], spec.get("lip_color", "a85a4e"), 0.55)
    parts.append(torus((ox, mouth_y, mouth_z), 0.019, 0.0052, lip,
                       rot=(math.radians(90), 0, 0), scale=(1.35, 0.5, 1),
                       major_seg=16, minor_seg=6))
    if spec.get("blush"):
        blush = mat("Blush", "d98a76", 0.8)
        for s in (1, -1):
            parts.append(ellipsoid(
                (ox + s * rx * 0.62, oy - ry * 0.72, oz + chin + hh * 0.34),
                (0.020, 0.010, 0.014), blush, seg=10, rings=8))

    # Beard / mustache
    if beard:
        beard_m = mat("Beard_" + spec["name"], spec["beard_color"], 0.95)
        full = 1.0 if beard == "full" else 0.8
        parts.append(ellipsoid(
            (ox, oy - ry * 0.42, oz + chin + hh * 0.10),
            (rx * 0.84 * full, ry * 0.74, hh * 0.30 * full),
            beard_m, seg=16, rings=12))
        parts.append(ellipsoid(
            (ox, oy - ry * 1.0, mouth_z + hh * 0.075),
            (0.030, 0.011, 0.009), beard_m, seg=10, rings=8))

    # Hair / headwear
    style = spec["hair_style"]
    hair_center = (ox, oy + 0.014, oz + chin + hh * 0.64)
    hair_radii = (rx + 0.010, ry + 0.013, hh * 0.54)
    if style in ("short", "bun", "ponytail", "grey_bun"):
        fringe = spec.get("fringe", False)
        z_cut = -0.012 if fringe else 0.018
        parts.append(shell_sphere(
            hair_center, hair_radii, hair_m,
            lambda v, zc=z_cut: v.y < -0.018 and v.z < zc))
        if style in ("bun", "grey_bun"):
            parts.append(ellipsoid(
                (ox, oy + ry * 0.78, oz + chin + hh * 0.86),
                (0.046, 0.046, 0.044), hair_m, seg=14, rings=10))
        if style == "ponytail":
            parts.append(tube(
                (ox, oy + ry * 0.72, oz + chin + hh * 0.88),
                (ox, oy + ry + 0.085, oz + chin - hh * 0.28),
                0.037, 0.019, hair_m, seg=12))
            parts.append(ellipsoid(
                (ox, oy + ry * 0.80, oz + chin + hh * 0.86),
                (0.040, 0.040, 0.040), hair_m, seg=12, rings=9))
            tie = mat("HairTie_" + spec["name"], spec.get("accent", "c0392b"), 0.7)
            parts.append(torus((ox, oy + ry * 0.86, oz + chin + hh * 0.78),
                               0.034, 0.009, tie,
                               rot=(math.radians(38), 0, 0),
                               major_seg=14, minor_seg=6))
    elif style in ("cap", "cap_back", "flat_cap"):
        cap_m = mat("Cap_" + spec["name"], spec["hat_color"], 0.85)
        # short hair visible at sides/back under the cap
        parts.append(shell_sphere(
            hair_center, hair_radii, hair_m,
            lambda v: v.y < -0.018 and v.z < 0.030))
        cap_center = (ox, oy + 0.006, oz + chin + hh * 0.70)
        parts.append(shell_sphere(
            cap_center, (rx + 0.016, ry + 0.018, hh * 0.46), cap_m,
            lambda v: v.z < -0.012))
        if style == "flat_cap":
            parts.append(ellipsoid(
                (ox, oy - ry - 0.028, oz + chin + hh * 0.66),
                (0.062, 0.045, 0.009), cap_m, seg=14, rings=8))
        else:
            back = 1 if style == "cap_back" else -1
            parts.append(ellipsoid(
                (ox, oy + back * (ry + 0.052), oz + chin + hh * 0.68),
                (0.068, 0.062, 0.008), cap_m, seg=14, rings=8,
                rot=(math.radians(back * -7), 0, 0)))
        parts.append(ellipsoid((ox, oy + 0.006, oz + chin + hh * 1.13),
                               (0.014, 0.014, 0.010), cap_m, seg=8, rings=6))
        if spec.get("ponytail"):
            parts.append(tube(
                (ox, oy + ry * 0.72, oz + chin + hh * 0.82),
                (ox, oy + ry + 0.080, oz + chin - hh * 0.30),
                0.036, 0.018, hair_m, seg=12))
            tie = mat("HairTie_" + spec["name"], spec.get("accent", "c0392b"), 0.7)
            parts.append(torus((ox, oy + ry * 0.84, oz + chin + hh * 0.72),
                               0.033, 0.009, tie,
                               rot=(math.radians(38), 0, 0),
                               major_seg=14, minor_seg=6))
    elif style in ("wide_hat", "souwester"):
        hat_m = mat("Hat_" + spec["name"], spec["hat_color"],
                    0.45 if style == "souwester" else 0.9)
        # hair at the nape
        parts.append(shell_sphere(
            hair_center, hair_radii, hair_m,
            lambda v: v.y < -0.018 and v.z < 0.030))
        brim_z = oz + chin + hh * 0.72
        brim_r = 0.165 if style == "wide_hat" else 0.168
        back_off = 0.035 if style == "souwester" else 0.0
        # drooping brim as a lathe ring
        # outer -> inner so the top face normal points up
        brim_profile = [(brim_r, brim_r * 1.06, -0.020),
                        (brim_r * 0.72, brim_r * 0.78, 0.004),
                        (rx * 0.9, ry * 0.9, 0.012)]
        parts.append(lathe(brim_profile, hat_m, seg=24, caps=False,
                           solidify=0.004,
                           matrix=Matrix.Translation((ox, oy + back_off, brim_z))))
        crown_profile = [(rx + 0.018, ry + 0.020, 0.0),
                         (rx + 0.014, ry + 0.016, hh * 0.30),
                         (rx * 0.82, ry * 0.85, hh * 0.42),
                         (0.02, 0.02, hh * 0.46)]
        parts.append(lathe(crown_profile, hat_m, seg=20,
                           matrix=Matrix.Translation((ox, oy + 0.004, brim_z))))
        band = mat("HatBand_" + spec["name"], spec.get("accent", "6b4a2a"), 0.8)
        parts.append(torus((ox, oy + 0.004, brim_z + 0.016),
                           rx + 0.020, 0.011, band, scale=(1, (ry + 0.02) / (rx + 0.02), 1.4),
                           major_seg=24, minor_seg=6))

    # Glasses / sunglasses
    if spec.get("glasses") or spec.get("sunglasses"):
        dark = spec.get("sunglasses")
        frame = mat("Glasses_" + spec["name"], "2a2a2e", 0.4, 0.3)
        lens = mat("Lens_" + spec["name"], "15181c" if dark else "bcd2dd",
                   0.15, 0.1)
        for s in (1, -1):
            gx = ox + s * eye_x
            gy = oy - ry * 0.92 - 0.010
            if dark:
                parts.append(box((gx, gy, eye_z), (0.052, 0.010, 0.036), lens))
            else:
                parts.append(torus((gx, gy, eye_z), 0.026, 0.0035, frame,
                                   rot=(math.radians(90), 0, 0),
                                   scale=(1.15, 1, 1), major_seg=18, minor_seg=5))
                parts.append(ellipsoid((gx, gy + 0.002, eye_z),
                                       (0.027, 0.004, 0.024), lens,
                                       seg=12, rings=8))
            parts.append(tube((gx + s * 0.030, gy + 0.004, eye_z + 0.008),
                              (ox + s * (rx + 0.004), oy + 0.002, eye_z + 0.010),
                              0.0032, 0.0032, frame, seg=6))
        parts.append(box((ox, oy - ry * 0.92 - 0.010, eye_z + 0.006),
                         (0.026, 0.006, 0.006), frame))

    if spec.get("earrings"):
        gold = mat("Gold", "c9a227", 0.3, 0.85)
        for s in (1, -1):
            parts.append(ellipsoid(
                (ox + s * (rx + 0.006), oy + 0.004, oz + chin + hh * 0.30),
                (0.008, 0.008, 0.010), gold, seg=8, rings=6))

    return merge(parts, "head", origin)


def build_torso(P, spec, hip_pivot, lean_matrix):
    """Torso + clothing details; pivot at hip centre. Lean applied."""
    top = mat("Top_" + spec["name"], spec["top_color"],
              spec.get("top_rough", 0.88))
    top2 = mat("Top2_" + spec["name"], spec.get("top_color2", spec["top_color"]),
               spec.get("top_rough", 0.88))
    style = spec["top_style"]
    hip_z, shoulder_z, neck_z = P["hip_z"], P["shoulder_z"], P["neck_z"]
    waist, chest, hip_rx = P["waist_rx"], P["chest_rx"], P["hip_rx"]
    belly = spec.get("belly", 1.0)
    parts = []

    def ring(rx, z, ry_factor=0.64):
        return (rx, rx * ry_factor, z)

    if style == "coat":
        profile = [ring(hip_rx * 1.14, hip_z - 0.26, 0.72),
                   ring(hip_rx * 1.06, hip_z - 0.10, 0.70),
                   ring(waist * 1.02, hip_z + 0.12),
                   ring(chest * 0.98, hip_z + 0.28),
                   ring(chest, shoulder_z - 0.05),
                   ring(P["shoulder_x"] * 0.94, shoulder_z + 0.015),
                   ring(0.105, neck_z - 0.015, 0.8),
                   ring(0.060, neck_z + 0.012, 0.85)]
    elif style == "cardigan":
        profile = [ring(hip_rx * 1.08, hip_z - 0.17, 0.72),
                   ring(waist * 1.05, hip_z + 0.06, 0.68),
                   ring(chest * 0.99, hip_z + 0.26),
                   ring(chest, shoulder_z - 0.05),
                   ring(P["shoulder_x"] * 0.94, shoulder_z + 0.015),
                   ring(0.105, neck_z - 0.015, 0.8),
                   ring(0.060, neck_z + 0.012, 0.85)]
    else:
        profile = [ring(waist * 1.10, hip_z - 0.035, 0.68 * belly),
                   ring(waist, hip_z + 0.11, 0.66 * belly),
                   ring(chest * 0.97, hip_z + 0.27),
                   ring(chest, shoulder_z - 0.05),
                   ring(P["shoulder_x"] * 0.94, shoulder_z + 0.015),
                   ring(0.105, neck_z - 0.015, 0.8),
                   ring(0.060, neck_z + 0.012, 0.85)]
    parts.append(lathe(profile, top, seg=22, matrix=lean_matrix))

    def L(p):
        """Apply lean transform to a point."""
        return tuple(lean_matrix @ Vector(p))

    def front_y(z, extra=0.0):
        # approximate torso front surface (-Y) at height z
        t = max(0.0, min(1.0, (z - hip_z) / max(0.01, shoulder_z - hip_z)))
        rx = waist + (chest - waist) * t
        return -(rx * 0.64 + extra)

    # Subtle bust for female figures under coat/cardigan/jacket
    if spec.get("female") and style in ("coat", "cardigan", "jacket"):
        for s in (1, -1):
            c = L((s * chest * 0.42, front_y(shoulder_z - 0.13) + 0.032,
                   shoulder_z - 0.13))
            parts.append(ellipsoid(c, (0.044, 0.024, 0.046), top,
                                   seg=12, rings=9))

    if style in ("jacket", "oilskin", "hoodie"):
        # zipper line
        z0 = hip_z + 0.02 if style != "hoodie" else hip_z + 0.05
        z1 = neck_z - 0.03
        parts.append(tube(L((0, front_y(z0, 0.002), z0)),
                          L((0, front_y(z1, 0.002), z1)),
                          0.007, 0.007, top2, seg=6))
        # collar
        c = L((0, 0.004, neck_z - 0.005))
        parts.append(torus(c, 0.072, 0.020, top2,
                           scale=(1, 0.92, 1.25), major_seg=20, minor_seg=7))
        # hem band
        c = L((0, 0, hip_z + 0.015))
        parts.append(torus(c, waist * 1.06, 0.016, top2,
                           scale=(1, 0.68, 1.5), major_seg=22, minor_seg=6))
        # pockets
        for s in (1, -1):
            c = L((s * waist * 0.62, front_y(hip_z + 0.13) + 0.012, hip_z + 0.13))
            parts.append(box(c, (0.085, 0.028, 0.10), top2,
                             rot=(math.radians(6), 0, s * math.radians(-8))))
    if style == "hoodie":
        # hood lump behind neck + kangaroo pocket + drawstrings
        c = L((0, 0.085, neck_z - 0.045))
        parts.append(ellipsoid(c, (0.085, 0.055, 0.075), top2, seg=14, rings=10))
        c = L((0, front_y(hip_z + 0.12) + 0.008, hip_z + 0.12))
        parts.append(box(c, (0.17, 0.035, 0.11), top2))
        string_m = mat("Drawstring_" + spec["name"], "f0ead8", 0.8)
        for s in (1, -1):
            parts.append(tube(
                L((s * 0.028, front_y(neck_z - 0.06, 0.004), neck_z - 0.06)),
                L((s * 0.034, front_y(neck_z - 0.17, 0.010), neck_z - 0.17)),
                0.005, 0.005, string_m, seg=6))
    if style == "sweater":
        c = L((0, 0.002, neck_z - 0.01))
        parts.append(torus(c, 0.068, 0.017, top2, scale=(1, 0.92, 1.3),
                           major_seg=20, minor_seg=7))
        c = L((0, 0, hip_z + 0.02))
        parts.append(torus(c, waist * 1.05, 0.018, top2, scale=(1, 0.68, 1.6),
                           major_seg=22, minor_seg=6))
        # chest stripe
        c = L((0, 0, shoulder_z - 0.16))
        parts.append(torus(c, chest * 0.995, 0.014, top2, scale=(1, 0.65, 1.7),
                           major_seg=24, minor_seg=6))
    if style in ("coat", "cardigan"):
        # buttons down the front
        btn = mat("Button_" + spec["name"], spec.get("accent", "2e2a26"), 0.5)
        n = 5 if style == "coat" else 4
        for i in range(n):
            z = neck_z - 0.10 - i * 0.105
            if z < hip_z - 0.18:
                break
            c = L((0.0, front_y(z, 0.006), z))
            parts.append(ellipsoid(c, (0.013, 0.008, 0.013), btn,
                                   seg=10, rings=8))
        # collar / lapels
        c = L((0, 0.006, neck_z - 0.002))
        parts.append(torus(c, 0.078, 0.022, top2, scale=(1, 0.92, 1.2),
                           major_seg=20, minor_seg=7))
        if style == "coat":
            # belt
            c = L((0, 0, hip_z + 0.10))
            belt = mat("Belt_" + spec["name"], spec.get("accent", "3a2c20"), 0.7)
            parts.append(torus(c, waist * 1.04, 0.017, belt,
                               scale=(1, 0.68, 1.55), major_seg=22, minor_seg=6))
            c = L((0, front_y(hip_z + 0.10, 0.012), hip_z + 0.10))
            parts.append(box(c, (0.05, 0.014, 0.04),
                             mat("Buckle", "b8b4a8", 0.35, 0.8)))
    if style == "oilskin":
        # bib front + shoulder straps + reflective band
        bib = mat("Bib_" + spec["name"], spec["bottom_color"], 0.42)
        c = L((0, front_y(hip_z + 0.22) + 0.016, hip_z + 0.22))
        parts.append(box(c, (0.24, 0.035, 0.34), bib,
                         rot=(math.radians(4), 0, 0)))
        for s in (1, -1):
            parts.append(tube(
                L((s * 0.085, front_y(shoulder_z - 0.04, 0.006), shoulder_z - 0.04)),
                L((s * 0.085, 0.10, shoulder_z + 0.01)),
                0.019, 0.019, bib, seg=8))
        refl = mat("Reflective", "cfd4d6", 0.3, 0.4)
        c = L((0, 0, hip_z + 0.16))
        parts.append(torus(c, waist * 1.07, 0.013, refl, scale=(1, 0.68, 1.6),
                           major_seg=22, minor_seg=6))
    if spec.get("scarf"):
        scarf = mat("Scarf_" + spec["name"], spec["scarf"], 0.95)
        c = L((0, 0.002, neck_z - 0.015))
        parts.append(torus(c, 0.088, 0.030, scarf, scale=(1, 0.94, 1.15),
                           major_seg=22, minor_seg=8))
        c = L((0.045, front_y(shoulder_z - 0.16, 0.012), shoulder_z - 0.17))
        parts.append(box(c, (0.072, 0.030, 0.30), scarf,
                         rot=(math.radians(5), 0, math.radians(4))))
        for i in range(4):  # fringe
            x = 0.045 - 0.030 + i * 0.020
            parts.append(tube(
                L((x, front_y(shoulder_z - 0.32, 0.012), shoulder_z - 0.32)),
                L((x, front_y(shoulder_z - 0.37, 0.012), shoulder_z - 0.37)),
                0.004, 0.004, scarf, seg=5))
    if spec.get("necklace"):
        pearl = mat("Pearl", "efe9dc", 0.35)
        c = L((0, -0.018, neck_z - 0.035))
        parts.append(torus(c, 0.062, 0.0075, pearl,
                           rot=(math.radians(24), 0, 0), scale=(1, 1, 1),
                           major_seg=22, minor_seg=6))

    return merge(parts, "torso", hip_pivot)


def build_pelvis(P, spec):
    bottom = mat("Bottom_" + spec["name"], spec["bottom_color"],
                 spec.get("bottom_rough", 0.9))
    hip_z, hip_rx, waist = P["hip_z"], P["hip_rx"], P["waist_rx"]
    style = spec["bottom_style"]
    parts = []
    pelvis_color = bottom
    if style == "skirt":
        pelvis_color = mat("Tights_" + spec["name"],
                           spec.get("tights_color", "3a3438"), 0.9)
    profile = [(hip_rx * 0.80, hip_rx * 0.58, hip_z - 0.165),
               (hip_rx, hip_rx * 0.68, hip_z - 0.07),
               (hip_rx * 0.99, hip_rx * 0.67, hip_z + 0.03),
               (waist * 1.04, waist * 0.70, hip_z + 0.105)]
    parts.append(lathe(profile, pelvis_color, seg=22))
    if style in ("jeans", "trousers", "oilskin_trousers"):
        # waistband + belt loops hint + front pockets
        band = mat("Waistband_" + spec["name"],
                   spec.get("bottom_color2", spec["bottom_color"]), 0.9)
        parts.append(torus((0, 0, hip_z + 0.085), waist * 1.03, 0.016, band,
                           scale=(1, 0.69, 1.5), major_seg=22, minor_seg=6))
        for s in (1, -1):
            parts.append(box((s * hip_rx * 0.60, -hip_rx * 0.58, hip_z + 0.015),
                             (0.058, 0.016, 0.072), band,
                             rot=(0, 0, s * math.radians(18))))
    if style == "skirt":
        skirt_m = mat("Skirt_" + spec["name"], spec["bottom_color"], 0.92)
        hem_z = P["knee_z"] - 0.06 if spec.get("skirt_long") else hip_z - 0.30
        profile = [(hip_rx * 1.03, hip_rx * 0.72, hip_z + 0.07),
                   (hip_rx * 1.10, hip_rx * 0.78, hip_z - 0.06),
                   (hip_rx * 1.32, hip_rx * 0.95, (hip_z + hem_z) / 2),
                   (hip_rx * 1.48, hip_rx * 1.06, hem_z)]
        # lathe wants bottom->top
        parts.append(lathe(list(reversed(profile)), skirt_m, seg=24,
                           caps=False, solidify=0.004))
        parts.append(torus((0, 0, hip_z + 0.065), waist * 1.05, 0.015, skirt_m,
                           scale=(1, 0.70, 1.5), major_seg=22, minor_seg=6))
    return merge(parts, "pelvis", (0, 0, hip_z))


def build_hand(P, spec, side, wrist):
    """Palm + 4 fingers + thumb; pivot at wrist. Palms face the thighs."""
    s = side
    glove = spec.get("gloves")
    skin = mat("Hand_" + spec["name"],
               glove if glove else spec["skin"], 0.7 if glove else 0.62)
    wx, wy, wz = wrist
    k = P["hand_scale"]
    palm = (wx + s * 0.004, wy - 0.006, wz - 0.052 * k)
    parts = [ellipsoid(palm, (0.021 * k, 0.043 * k, 0.054 * k), skin,
                       seg=14, rings=10)]
    lengths = [0.056, 0.069, 0.065, 0.050]
    for i, dy in enumerate((-0.031, -0.0105, 0.0105, 0.031)):
        start = (palm[0], palm[1] + dy * k, wz - 0.098 * k)
        end = (palm[0] - s * 0.010 * k, palm[1] + dy * 0.88 * k,
               wz - (0.098 + lengths[i]) * k)
        parts.extend(capsule(start, end, 0.0098 * k, skin, seg=8))
    # thumb on the front side
    parts.extend(capsule(
        (palm[0] - s * 0.008 * k, palm[1] - 0.036 * k, wz - 0.045 * k),
        (palm[0] - s * 0.020 * k, palm[1] - 0.052 * k, wz - 0.102 * k),
        0.0115 * k, skin, seg=8))
    if spec.get("watch") and s == 1:
        strap = mat("WatchStrap", "23272c", 0.6)
        face = mat("WatchFace", "10151c", 0.25, 0.4)
        parts.append(torus((wx, wy, wz + 0.018), 0.041, 0.010, strap,
                           scale=(1, 0.92, 1.5), major_seg=18, minor_seg=6))
        parts.append(box((wx + s * 0.042, wy, wz + 0.018),
                         (0.014, 0.040, 0.046), face))
    return merge(parts, "handL" if s == 1 else "handR", wrist)


def build_foot(P, spec, side, ankle):
    s = side
    ax, ay, az = ankle
    style = spec["shoe_style"]
    shoe = mat("Shoe_" + spec["name"], spec["shoe_color"],
               0.45 if style == "rubber" else 0.75)
    shoe2 = mat("Shoe2_" + spec["name"], spec.get("shoe_color2", "e8e4da"), 0.8)
    k = P["foot_scale"]
    parts = []
    if style == "flat":
        parts.append(ellipsoid((ax, ay - 0.048 * k, 0.016),
                               (0.047 * k, 0.118 * k, 0.016), shoe2,
                               seg=14, rings=8))
        parts.append(ellipsoid((ax, ay - 0.045 * k, 0.040),
                               (0.046 * k, 0.112 * k, 0.034), shoe,
                               seg=14, rings=10))
        parts.append(box((ax, ay + 0.062 * k, 0.020),
                         (0.070 * k, 0.045 * k, 0.040), shoe))
    else:
        sole_h = 0.024 if style in ("boot", "rubber") else 0.020
        parts.append(ellipsoid((ax, ay - 0.050 * k, sole_h),
                               (0.054 * k, 0.128 * k, sole_h), shoe2,
                               seg=14, rings=8))
        upper_z = 0.058 if style != "rubber" else 0.062
        parts.append(ellipsoid((ax, ay - 0.046 * k, upper_z),
                               (0.051 * k, 0.118 * k, 0.046 * k), shoe,
                               seg=14, rings=10))
        # toe cap
        parts.append(ellipsoid((ax, ay - 0.138 * k, 0.048),
                               (0.048 * k, 0.045 * k, 0.038 * k), shoe2,
                               seg=12, rings=9))
        if style in ("boot", "ankle_boot"):
            parts.append(limb_between((ax, ay + 0.004, az + 0.115),
                                      (ax, ay + 0.002, az - 0.030),
                                      0.061 * k, 0.058 * k, shoe, seg=14))
            lace = mat("Lace_" + spec["name"], spec.get("accent", "3a2c20"), 0.9)
            for i in range(3):
                z = az + 0.015 + i * 0.034
                parts.append(box((ax, ay - 0.052 * k, z),
                                 (0.055 * k, 0.012, 0.010), lace))
        elif style == "sneaker":
            parts.append(torus((ax, ay + 0.002, az + 0.012), 0.046 * k, 0.015,
                               shoe, scale=(1, 1.12, 1.2),
                               major_seg=16, minor_seg=6))
            lace = mat("Lace_" + spec["name"], "f0ead8", 0.9)
            for i in range(3):
                parts.append(box((ax, ay - (0.070 + i * 0.026) * k,
                                  0.088 - i * 0.010),
                                 (0.052 * k, 0.014, 0.009), lace,
                                 rot=(math.radians(-18), 0, 0)))
            # side stripe
            stripe = mat("Stripe_" + spec["name"], spec.get("accent", "c0392b"), 0.7)
            parts.append(box((ax + s * 0.050 * k, ay - 0.030 * k, 0.052),
                             (0.008, 0.110 * k, 0.020), stripe,
                             rot=(0, 0, 0)))
    return merge(parts, "footL" if s == 1 else "footR", ankle)


def build_backpack(P, spec, lean_matrix):
    """Backpack (+ straps, shell, mat roll, bottle); pivot at torso centre."""
    pack = mat("Backpack_" + spec["name"], spec["backpack_color"], 0.85)
    pack2 = mat("Backpack2_" + spec["name"],
                spec.get("backpack_color2", "3c4046"), 0.85)
    hip_z, shoulder_z = P["hip_z"], P["shoulder_z"]
    k = spec.get("backpack_scale", 1.0)
    cy = P["chest_rx"] * 0.64 + 0.085 * k  # behind the back (+Y)
    cz = (hip_z + shoulder_z) / 2 + 0.02
    parts = []

    def L(p):
        return tuple(lean_matrix @ Vector(p))

    body = superellipsoid((0, cy, cz), (0.185 * k, 0.105 * k, 0.27 * k),
                          pack, exponent=0.5)
    # lean the body around the hip pivot
    body.data.transform(lean_matrix)
    parts.append(body)
    pocket = superellipsoid((0, cy + 0.095 * k, cz - 0.06 * k),
                            (0.135 * k, 0.045 * k, 0.16 * k), pack2,
                            exponent=0.5)
    pocket.data.transform(lean_matrix)
    parts.append(pocket)
    lid = superellipsoid((0, cy, cz + 0.265 * k),
                         (0.165 * k, 0.095 * k, 0.055 * k), pack2, exponent=0.5)
    lid.data.transform(lean_matrix)
    parts.append(lid)
    # shoulder straps over the chest
    for s in (1, -1):
        parts.append(tube(
            L((s * 0.105, -(P["chest_rx"] * 0.60), shoulder_z - 0.03)),
            L((s * 0.115, 0.06, shoulder_z + 0.035)),
            0.029 * k, 0.029 * k, pack2, seg=8))
        parts.append(tube(
            L((s * 0.105, -(P["chest_rx"] * 0.60), shoulder_z - 0.03)),
            L((s * 0.125, -(P["waist_rx"] * 0.62), hip_z + 0.10)),
            0.027 * k, 0.027 * k, pack2, seg=8))
    # chest strap + buckle
    parts.append(box(L((0, -(P["chest_rx"] * 0.66), shoulder_z - 0.17)),
                     (0.20 * k + 0.02, 0.018, 0.032), pack2))
    parts.append(box(L((0, -(P["chest_rx"] * 0.66) - 0.008, shoulder_z - 0.17)),
                     (0.045, 0.016, 0.040), mat("Buckle", "b8b4a8", 0.35, 0.8)))
    # hip belt
    belt = torus((0, 0, hip_z + 0.075), P["waist_rx"] * 1.10, 0.026 * k + 0.004, pack2,
                 scale=(1, 0.72, 1.35), major_seg=24, minor_seg=7)
    belt.data.transform(lean_matrix)
    parts.append(belt)
    # pilgrim shell on the back pocket: ridged fan + red cross
    if spec.get("shell"):
        shell_m = mat("Shell", "f2ead8", 0.55)
        cx, cyy, czz = 0, cy + 0.145 * k, cz - 0.10 * k
        verts, faces = [(cx, cyy, czz)], []
        n = 13
        for i in range(n):
            a = math.radians(-72 + 144 * i / (n - 1))
            r = 0.062 * (1.0 if i % 2 == 0 else 0.90)
            verts.append((cx + r * math.sin(a), cyy + 0.006 * math.cos(a * 2),
                          czz + r * math.cos(a)))
        for i in range(n - 1):
            faces.append((0, i + 2, i + 1))
        mesh = bpy.data.meshes.new("shell")
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        shell_obj = bpy.data.objects.new("shell", mesh)
        bpy.context.collection.objects.link(shell_obj)
        mod = shell_obj.modifiers.new("Thickness", "SOLIDIFY")
        mod.thickness = 0.005
        apply_modifiers(shell_obj)
        finish(shell_obj, shell_m)
        shell_obj.data.transform(lean_matrix)
        parts.append(shell_obj)
        red = mat("ShellCross", "b02a20", 0.6)
        for size, off in (((0.016, 0.008, 0.052), (0, 0.010, 0.026)),
                          ((0.040, 0.008, 0.016), (0, 0.010, 0.034))):
            cross = box((cx + off[0], cyy + off[1], czz + off[2]), size, red)
            cross.data.transform(lean_matrix)
            parts.append(cross)
    # sleeping-mat roll on top
    if spec.get("mat_roll"):
        roll = mat("MatRoll_" + spec["name"], spec["mat_roll"], 0.9)
        parts.append(tube(L((-0.17 * k, cy, cz + 0.345 * k)),
                          L((0.17 * k, cy, cz + 0.345 * k)),
                          0.055 * k, 0.055 * k, roll, seg=14))
        for s in (1, -1):
            parts.append(tube(L((s * 0.10 * k - 0.013, cy, cz + 0.345 * k)),
                              L((s * 0.10 * k + 0.013, cy, cz + 0.345 * k)),
                              0.058 * k, 0.058 * k, pack2, seg=10))
    # water bottle in side pocket
    if spec.get("bottle"):
        bottle = mat("Bottle", "7fb6c9", 0.3)
        bx = 0.20 * k
        parts.append(tube(L((bx, cy, cz - 0.16 * k)),
                          L((bx, cy, cz + 0.02 * k)), 0.038, 0.038, bottle,
                          seg=12))
        parts.append(tube(L((bx, cy, cz + 0.02 * k)),
                          L((bx, cy, cz + 0.07 * k)), 0.020, 0.016,
                          mat("BottleCap", "2e5a74", 0.5), seg=10))
    pivot = L((0, cy, cz))
    return merge(parts, "backpack", pivot)


def build_pole(spec, side, grip, ground_point, name):
    shaft = mat("Pole_" + spec["name"], "8a8f96", 0.35, 0.7)
    grip_m = mat("PoleGrip", "2c2c30", 0.8)
    parts = [tube(grip, ground_point, 0.011, 0.009, shaft, seg=8)]
    # handle above the grip + wrist strap
    top = (grip[0], grip[1] + 0.01, grip[2] + 0.085)
    parts.append(tube((grip[0], grip[1], grip[2] - 0.03), top,
                      0.016, 0.015, grip_m, seg=8))
    parts.append(torus((grip[0], grip[1] + 0.035, grip[2] + 0.045),
                       0.034, 0.006, grip_m, rot=(math.radians(20), 0, 0),
                       major_seg=14, minor_seg=5))
    # basket + tip at the ground end
    parts.append(torus((ground_point[0], ground_point[1], 0.045),
                       0.030, 0.007, grip_m, major_seg=12, minor_seg=5))
    parts.append(tube((ground_point[0], ground_point[1], 0.05),
                      (ground_point[0], ground_point[1], 0.0),
                      0.009, 0.003, shaft, seg=8))
    return merge(parts, name, grip)


def build_cane(spec, grip, ground_point):
    wood = mat("Cane", "6b4a2a", 0.65)
    parts = [tube((grip[0], grip[1], grip[2] - 0.02), ground_point,
                  0.013, 0.011, wood, seg=10)]
    # crook handle
    parts.append(torus((grip[0], grip[1] - 0.030, grip[2] + 0.018),
                       0.038, 0.012, wood, rot=(0, math.radians(90), 0),
                       major_seg=18, minor_seg=7))
    parts.append(tube((ground_point[0], ground_point[1], 0.05),
                      (ground_point[0], ground_point[1], 0.0),
                      0.014, 0.014, mat("CaneTip", "2c2c30", 0.8), seg=8))
    return merge(parts, "cane", grip)


def build_handbag(P, spec, lean_matrix):
    bag = mat("Handbag_" + spec["name"], spec["handbag"], 0.6)
    hip_z, shoulder_z = P["hip_z"], P["shoulder_z"]

    def L(p):
        return tuple(lean_matrix @ Vector(p))

    bag_center = (P["hip_rx"] + 0.085, -0.01, hip_z - 0.06)
    body = superellipsoid(bag_center, (0.045, 0.115, 0.105), bag, exponent=0.5)
    body.data.transform(lean_matrix)
    flap = superellipsoid((bag_center[0] + 0.012, bag_center[1],
                           bag_center[2] + 0.055),
                          (0.040, 0.105, 0.055),
                          mat("HandbagFlap_" + spec["name"],
                              spec.get("accent", "2e2a26"), 0.6), exponent=0.5)
    flap.data.transform(lean_matrix)
    parts = [body, flap]
    # strap diagonally across the torso to the opposite shoulder
    parts.append(tube(L((bag_center[0] - 0.01, -0.03, hip_z + 0.03)),
                      L((-P["shoulder_x"] * 0.72, -0.055, shoulder_z + 0.01)),
                      0.013, 0.013, bag, seg=8))
    parts.append(ellipsoid(L((bag_center[0] + 0.052, bag_center[1],
                              bag_center[2] + 0.045)),
                           (0.010, 0.020, 0.016),
                           mat("Gold", "c9a227", 0.3, 0.85), seg=8, rings=6))
    return merge(parts, "handbag", L(bag_center))


# ---------------------------------------------------------------------------
# Character assembly
# ---------------------------------------------------------------------------

def proportions(spec):
    H = spec["height"]
    child = spec.get("child", False)
    female = spec.get("female", False)
    build = spec.get("build", 1.0)
    P = {"H": H}
    P["hip_z"] = H * (0.50 if child else 0.52)
    P["knee_z"] = H * (0.26 if child else 0.275)
    P["ankle_z"] = H * 0.052
    P["shoulder_z"] = H * (0.795 if child else 0.825)
    P["neck_z"] = H * (0.82 if child else 0.855)
    P["chin_dz"] = 0.018
    P["head_h"] = (H - P["neck_z"] - P["chin_dz"]) / 1.045
    P["head_rx"] = (0.080 if child else 0.072 if female else 0.076) * (H / 1.75) ** 0.35
    P["head_ry"] = P["head_rx"] * 1.14
    P["neck_r"] = 0.040 if child else 0.048 if not female else 0.043
    P["shoulder_x"] = (0.132 if child else 0.172 if female else 0.198) * build
    P["hip_x"] = (0.068 if child else 0.098 if female else 0.092) * build
    P["chest_rx"] = (0.128 if child else 0.162 if female else 0.184) * build
    P["waist_rx"] = (0.112 if child else 0.134 if female else 0.154) * build
    P["hip_rx"] = (0.118 if child else 0.182 if female else 0.170) * build
    P["upper_arm_len"] = H * (0.148 if child else 0.166)
    P["forearm_len"] = H * (0.132 if child else 0.150)
    P["arm_r"] = (0.040 if child else 0.050 if female else 0.057) * build
    P["thigh_r"] = (0.056 if child else 0.078 if female else 0.083) * build
    P["shin_r"] = (0.042 if child else 0.053 if female else 0.057) * build
    P["hand_scale"] = 0.72 if child else 0.92 if female else 1.0
    P["foot_scale"] = 0.72 if child else 0.90 if female else 1.0
    return P


def build_character(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "METERS"

    P = proportions(spec)
    hip_z, knee_z, ankle_z = P["hip_z"], P["knee_z"], P["ankle_z"]
    shoulder_z, neck_z = P["shoulder_z"], P["neck_z"]
    lean = spec.get("lean", 0.0)
    # rotate upper body forward (-Y) around the hip pivot
    lean_matrix = (Matrix.Translation((0, 0, hip_z))
                   @ Matrix.Rotation(lean, 4, "X")
                   @ Matrix.Translation((0, 0, -hip_z)))

    def L(p):
        return tuple(lean_matrix @ Vector(p))

    skin = mat("Skin_" + spec["name"], spec["skin"], 0.62)
    top = mat("Top_" + spec["name"], spec["top_color"],
              spec.get("top_rough", 0.88))
    top2 = mat("Top2_" + spec["name"], spec.get("top_color2", spec["top_color"]),
               spec.get("top_rough", 0.88))
    bottom = mat("Bottom_" + spec["name"], spec["bottom_color"],
                 spec.get("bottom_rough", 0.9))
    bottom2 = mat("Bottom2_" + spec["name"],
                  spec.get("bottom_color2", spec["bottom_color"]), 0.9)

    root = bpy.data.objects.new(spec["name"], None)
    bpy.context.collection.objects.link(root)
    root["character"] = spec["name"]
    root["height_m"] = spec["height"]
    root["description"] = spec.get("description", "")

    pelvis = build_pelvis(P, spec)
    torso = build_torso(P, spec, (0, 0, hip_z), lean_matrix)
    head_origin = L((0, 0, neck_z))
    head = build_head(P, spec, head_origin)

    objects = [root, pelvis, torso, head]
    joints = {}

    # ---- arms -------------------------------------------------------------
    for side, tag in ((1, "L"), (-1, "R")):
        shoulder = L((side * P["shoulder_x"], 0, shoulder_z))
        elbow = (shoulder[0] + side * 0.038, shoulder[1] - 0.008,
                 shoulder[2] - P["upper_arm_len"])
        wrist = (elbow[0] + side * 0.012, elbow[1] - 0.038,
                 elbow[2] - P["forearm_len"])
        joints[f"arm{tag}"] = (shoulder, elbow, wrist)

        short_sleeve = spec.get("short_sleeves", False)
        upper_parts = []
        # deltoid / shoulder cap
        upper_parts.append(ellipsoid(
            (shoulder[0] + side * 0.004, shoulder[1], shoulder[2] - 0.004),
            (P["arm_r"] * 1.02, P["arm_r"] * 0.95, P["arm_r"] * 1.22),
            top, seg=14, rings=10))
        if short_sleeve:
            mid = tuple(Vector(shoulder).lerp(Vector(elbow), 0.55))
            upper_parts.append(limb_between(shoulder, mid,
                                            P["arm_r"] * 1.08, P["arm_r"] * 1.02,
                                            top))
            upper_parts.append(limb_between(mid, elbow,
                                            P["arm_r"] * 0.82, P["arm_r"] * 0.78,
                                            skin))
            upper_parts.append(torus(mid, P["arm_r"] * 1.03, 0.011, top2,
                                     scale=(1, 0.92, 1.5),
                                     major_seg=16, minor_seg=6))
        else:
            upper_parts.append(limb_between(shoulder, elbow,
                                            P["arm_r"] * 1.02, P["arm_r"] * 0.86,
                                            top))
        if spec.get("reflective"):
            refl = mat("Reflective", "cfd4d6", 0.3, 0.4)
            band_p = tuple(Vector(shoulder).lerp(Vector(elbow), 0.72))
            upper_parts.append(torus(band_p, P["arm_r"] * 0.94, 0.010, refl,
                                     scale=(1, 0.92, 1.6),
                                     major_seg=16, minor_seg=6))
        arm_upper = merge(upper_parts, f"arm{tag}_upper", shoulder)

        lower_parts = []
        forearm_mat = skin if short_sleeve else top
        lower_parts.append(limb_between(elbow, wrist,
                                        P["arm_r"] * 0.84, P["arm_r"] * 0.66,
                                        forearm_mat))
        if not short_sleeve:
            cuff_p = tuple(Vector(elbow).lerp(Vector(wrist), 0.90))
            lower_parts.append(torus(cuff_p, P["arm_r"] * 0.70, 0.011, top2,
                                     scale=(1, 0.92, 1.5),
                                     major_seg=16, minor_seg=6))
        if spec.get("reflective"):
            refl = mat("Reflective", "cfd4d6", 0.3, 0.4)
            band_p = tuple(Vector(elbow).lerp(Vector(wrist), 0.55))
            lower_parts.append(torus(band_p, P["arm_r"] * 0.78, 0.010, refl,
                                     scale=(1, 0.92, 1.6),
                                     major_seg=16, minor_seg=6))
        arm_lower = merge(lower_parts, f"arm{tag}_lower", elbow)
        hand = build_hand(P, spec, side, wrist)
        objects += [arm_upper, arm_lower, hand]
        joints[f"arm{tag}_objs"] = (arm_upper, arm_lower, hand)

    # ---- legs -------------------------------------------------------------
    bottom_style = spec["bottom_style"]
    for side, tag in ((1, "L"), (-1, "R")):
        hip = (side * P["hip_x"], 0, hip_z)
        knee = (side * (P["hip_x"] + 0.006), -0.006, knee_z)
        ankle = (side * (P["hip_x"] + 0.012), 0.008, ankle_z)

        thigh_parts = []
        if bottom_style == "shorts":
            mid = tuple(Vector(hip).lerp(Vector(knee), 0.52))
            thigh_parts.append(limb_between(hip, mid, P["thigh_r"] * 1.06,
                                            P["thigh_r"] * 1.0, bottom))
            thigh_parts.append(torus(mid, P["thigh_r"] * 1.01, 0.012, bottom2,
                                     scale=(1, 0.92, 1.4),
                                     major_seg=18, minor_seg=6))
            thigh_parts.append(limb_between(mid, knee, P["thigh_r"] * 0.82,
                                            P["thigh_r"] * 0.72, skin))
        elif bottom_style == "skirt":
            tights = mat("Tights_" + spec["name"],
                         spec.get("tights_color", "3a3438"), 0.9)
            thigh_parts.append(limb_between(hip, knee, P["thigh_r"],
                                            P["thigh_r"] * 0.74, tights))
        else:
            thigh_parts.append(limb_between(hip, knee, P["thigh_r"],
                                            P["thigh_r"] * 0.74, bottom))
        leg_upper = merge(thigh_parts, f"leg{tag}_upper", hip)

        shin_parts = []
        if bottom_style in ("shorts",):
            shin_parts.append(limb_between(knee, ankle, P["shin_r"],
                                           P["shin_r"] * 0.72, skin))
            sock = mat("Sock_" + spec["name"], spec.get("sock_color", "e8e4da"), 0.9)
            sock_p = tuple(Vector(knee).lerp(Vector(ankle), 0.86))
            shin_parts.append(torus(sock_p, P["shin_r"] * 0.78, 0.013, sock,
                                    scale=(1, 0.92, 1.7),
                                    major_seg=16, minor_seg=6))
        elif bottom_style == "skirt":
            tights = mat("Tights_" + spec["name"],
                         spec.get("tights_color", "3a3438"), 0.9)
            shin_parts.append(limb_between(knee, ankle, P["shin_r"],
                                           P["shin_r"] * 0.70, tights))
        elif bottom_style == "oilskin_trousers":
            # yellow trouser to below the knee, then tall rubber boot
            boot_top = tuple(Vector(knee).lerp(Vector(ankle), 0.16))
            shin_parts.append(limb_between(knee, boot_top, P["shin_r"] * 1.12,
                                           P["shin_r"] * 1.10, bottom))
            boot = mat("Shoe_" + spec["name"], spec["shoe_color"], 0.45)
            shin_parts.append(limb_between(boot_top, ankle,
                                           P["shin_r"] * 1.28, P["shin_r"] * 1.16,
                                           boot))
            shin_parts.append(torus(boot_top, P["shin_r"] * 1.30, 0.012, boot,
                                    scale=(1, 0.92, 1.3),
                                    major_seg=18, minor_seg=6))
            if spec.get("reflective"):
                refl = mat("Reflective", "cfd4d6", 0.3, 0.4)
                band_p = tuple(Vector(knee).lerp(Vector(ankle), 0.62))
                shin_parts.append(torus(band_p, P["shin_r"] * 1.24, 0.010, refl,
                                        scale=(1, 0.92, 1.6),
                                        major_seg=18, minor_seg=6))
        else:
            shin_parts.append(limb_between(knee, ankle, P["shin_r"] * 1.02,
                                           P["shin_r"] * 0.74, bottom))
            cuff_p = tuple(Vector(knee).lerp(Vector(ankle), 0.93))
            shin_parts.append(torus(cuff_p, P["shin_r"] * 0.78, 0.012, bottom2,
                                    scale=(1, 0.92, 1.5),
                                    major_seg=16, minor_seg=6))
        leg_lower = merge(shin_parts, f"leg{tag}_lower", knee)
        foot = build_foot(P, spec, side, ankle)
        objects += [leg_upper, leg_lower, foot]
        joints[f"leg{tag}_objs"] = (leg_upper, leg_lower, foot)

    # ---- accessories --------------------------------------------------------
    extras = []
    if spec.get("backpack_color"):
        extras.append((build_backpack(P, spec, lean_matrix), torso))
    if spec.get("handbag"):
        extras.append((build_handbag(P, spec, lean_matrix), torso))
    if spec.get("poles"):
        for side, tag in ((1, "L"), (-1, "R")):
            if spec["poles"] == "right" and tag == "L":
                continue
            shoulder, elbow, wrist = joints[f"arm{tag}"]
            grip = (wrist[0], wrist[1] - 0.006, wrist[2] - 0.055)
            ground = (wrist[0] + side * 0.10, wrist[1] - 0.30, 0.0)
            pole = build_pole(spec, side, grip, ground, f"pole{tag}")
            hand_obj = joints[f"arm{tag}_objs"][2]
            extras.append((pole, hand_obj))
    if spec.get("cane"):
        shoulder, elbow, wrist = joints["armR"]
        grip = (wrist[0], wrist[1] - 0.010, wrist[2] - 0.060)
        ground = (wrist[0] - 0.06, wrist[1] - 0.16, 0.0)
        cane = build_cane(spec, grip, ground)
        extras.append((cane, joints["armR_objs"][2]))

    # ---- parenting (top-down so matrix_world is current) -------------------
    parent_to(pelvis, root)
    parent_to(torso, pelvis)
    parent_to(head, torso)
    for tag in ("L", "R"):
        arm_upper, arm_lower, hand = joints[f"arm{tag}_objs"]
        parent_to(arm_upper, torso)
        parent_to(arm_lower, arm_upper)
        parent_to(hand, arm_lower)
        leg_upper, leg_lower, foot = joints[f"leg{tag}_objs"]
        parent_to(leg_upper, pelvis)
        parent_to(leg_lower, leg_upper)
        parent_to(foot, leg_lower)
    for obj, parent in extras:
        parent_to(obj, parent)
        objects.append(obj)

    # ---- export -------------------------------------------------------------
    OUT.mkdir(parents=True, exist_ok=True)
    filepath = OUT / (spec["name"] + ".glb")
    tris = triangle_count(objects)
    deselect()
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_extras=True,
    )
    info = {
        "name": spec["name"],
        "file": spec["name"] + ".glb",
        "description": spec.get("description", ""),
        "height_m": spec["height"],
        "triangles": tris,
        "objects": [
            {
                "name": o.name,
                "parent": o.parent.name if o.parent else None,
                "pivot_blender_m": [round(v, 4) for v in o.matrix_world.translation],
            }
            for o in objects
        ],
        "joints": [o.name for o in objects if o.type == "MESH"],
    }
    print(f"EXPORTED {filepath} triangles={tris} objects={len(objects)}")
    return info


# ---------------------------------------------------------------------------
# Character roster
# ---------------------------------------------------------------------------

CHARACTERS = [
    {
        "name": "player", "height": 1.75,
        "description": "Spielerfigur: dunkle Jacke, Jeans, Sneakers, kurzer Bart",
        "skin": "d9a37e", "hair_style": "short", "hair_color": "3a2a1c",
        "beard": "short", "beard_color": "3a2a1c", "eye_color": "3d2c1a",
        "top_style": "jacket", "top_color": "24404f", "top_color2": "182c38",
        "bottom_style": "jeans", "bottom_color": "2e4a6b",
        "bottom_color2": "3d5f85",
        "shoe_style": "sneaker", "shoe_color": "e8e4da",
        "shoe_color2": "f4f1ea", "accent": "c0392b", "watch": True,
    },
    {
        "name": "pilgrim_m", "height": 1.76, "lean": 0.035,
        "description": "Pilger: Schlapphut, Sonnenbrille, grosser Rucksack mit Muschel, zwei Stoecke, Shorts, Wanderstiefel",
        "skin": "c98d5f", "hair_style": "wide_hat", "hair_color": "4a3421",
        "hat_color": "b8a67a", "accent": "6b4a2a", "sunglasses": True,
        "beard": "short", "beard_color": "4a3421",
        "top_style": "jacket", "top_color": "c25e2e", "top_color2": "9c4a22",
        "bottom_style": "shorts", "bottom_color": "8a7a5a",
        "bottom_color2": "6f6247", "sock_color": "d8d2c4",
        "shoe_style": "boot", "shoe_color": "6b4a2a", "shoe_color2": "3a2c20",
        "backpack_color": "b03a2e", "backpack_color2": "3c4046",
        "shell": True, "mat_roll": "2e6b8a", "bottle": True, "poles": "both",
    },
    {
        "name": "pilgrim_f", "height": 1.68, "female": True, "lean": 0.03,
        "description": "Pilgerin: Pferdeschwanz, Kappe, Rucksack mit Muschel, Stoecke, Leggings",
        "skin": "e3b08a", "hair_style": "cap", "ponytail": True,
        "hair_color": "5a3a22",
        "hat_color": "1f7a78", "accent": "e8b400", "blush": True,
        "top_style": "jacket", "top_color": "7a2e6b", "top_color2": "5e2152",
        "bottom_style": "leggings", "bottom_color": "2c2c34",
        "bottom_color2": "3c3c46",
        "shoe_style": "sneaker", "shoe_color": "8a8f96",
        "shoe_color2": "f4f1ea", "accent": "d94f8a",
        "backpack_color": "1f7a78", "backpack_color2": "2c2c34",
        "backpack_scale": 0.92,
        "shell": True, "bottle": True, "poles": "both",
    },
    {
        "name": "local_m", "height": 1.73, "build": 1.04, "belly": 1.12,
        "description": "Einheimischer: Schiebermuetze, senfgelber Pullover, braune Hose",
        "skin": "d9a37e", "hair_style": "flat_cap", "hair_color": "2e2118",
        "hat_color": "2e3a4a", "beard": "short", "beard_color": "2e2118",
        "top_style": "sweater", "top_color": "c9962e", "top_color2": "8a5a2e",
        "bottom_style": "trousers", "bottom_color": "5a4632",
        "bottom_color2": "4a3828",
        "shoe_style": "sneaker", "shoe_color": "4a3828",
        "shoe_color2": "d8d2c4", "accent": "c9962e",
    },
    {
        "name": "local_f", "height": 1.65, "female": True,
        "description": "Einheimische: Dutt, bordeauxroter Mantel, Schal, Rock, Handtasche",
        "skin": "e8b894", "hair_style": "bun", "hair_color": "241a12",
        "blush": True, "earrings": True, "lip_color": "b04a52",
        "top_style": "coat", "top_color": "6e2434", "top_color2": "571c29",
        "accent": "2e2a26", "scarf": "e8dcc4",
        "bottom_style": "skirt", "bottom_color": "33303a",
        "tights_color": "2a262c",
        "shoe_style": "ankle_boot", "shoe_color": "2e2118",
        "shoe_color2": "1c1410", "handbag": "8a5a2e",
    },
    {
        "name": "fisher", "height": 1.78, "build": 1.10,
        "description": "Fischer: gelbes Oelzeug mit Latz, Suedwester, gruene Gummistiefel, Reflexstreifen, Handschuhe",
        "skin": "c98d5f", "hair_style": "souwester", "hair_color": "6b5a48",
        "hat_color": "e8b400", "accent": "2e2a26",
        "beard": "full", "beard_color": "7a6a58",
        "top_style": "oilskin", "top_color": "e8b400", "top_color2": "c99600",
        "top_rough": 0.42,
        "bottom_style": "oilskin_trousers", "bottom_color": "e0aa00",
        "bottom_rough": 0.42,
        "shoe_style": "rubber", "shoe_color": "2e5a34", "shoe_color2": "1c1c1e",
        "gloves": "d96c26", "reflective": True,
    },
    {
        "name": "child", "height": 1.20, "child": True,
        "description": "Kind: Kappe rueckwaerts, gruener Hoodie, Shorts, kleiner Rucksack",
        "skin": "eec39a", "hair_style": "cap_back", "hair_color": "c9a24a",
        "hat_color": "c0392b", "accent": "f4f1ea", "fringe": True,
        "blush": True,
        "top_style": "hoodie", "top_color": "3d9b4f", "top_color2": "2e7a3d",
        "short_sleeves": True,
        "bottom_style": "shorts", "bottom_color": "2e5a8a",
        "bottom_color2": "244a72", "sock_color": "f4f1ea",
        "shoe_style": "sneaker", "shoe_color": "c0392b",
        "shoe_color2": "f4f1ea",
        "backpack_color": "2e6bba", "backpack_color2": "e8b400",
        "backpack_scale": 0.62,
    },
    {
        "name": "elder", "height": 1.62, "female": True, "lean": 0.13,
        "description": "Aeltere Dame: grauer Dutt, Brille, Strickjacke, langer Rock, Gehstock, Perlenkette",
        "skin": "e3b08a", "hair_style": "grey_bun", "hair_color": "c9c4bc",
        "glasses": True, "blush": True, "necklace": True,
        "top_style": "cardigan", "top_color": "9a7ab8", "top_color2": "7d5f9c",
        "accent": "efe9dc",
        "bottom_style": "skirt", "bottom_color": "5a2e4a", "skirt_long": True,
        "tights_color": "4a3a42",
        "shoe_style": "flat", "shoe_color": "2c2622", "shoe_color2": "1c1815",
        "cane": True,
    },
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    infos = []
    for spec in CHARACTERS:
        infos.append(build_character(spec))
    manifest = {
        "project": "GTA Fisterra characters",
        "units": "metres",
        "glb_orientation": "Y up, character faces +Z, feet at y=0",
        "animation": (
            "No armature/skinning. Joint objects with pivots on the joints: "
            "root>pelvis>torso>head, armL_upper>armL_lower>handL (same R), "
            "legL_upper>legL_lower>footL (same R). In GLB space limb swing "
            "and elbow/knee bend are rotation.x, head turn rotation.y, "
            "nod rotation.x. Rest pose: arms down, slight A-stance."
        ),
        "source": "Procedural Blender Python (scripts/build_characters.py); "
                  "flat materials, no external textures or copied assets",
        "characters": infos,
    }
    path = OUT / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"WROTE {path}")
    for info in infos:
        print(f"  {info['file']}: {info['triangles']} triangles, "
              f"{len(info['objects'])} objects, height {info['height_m']} m")
    print("DONE characters")


if __name__ == "__main__":
    main()
