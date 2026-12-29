"""The board in Blender, as tools/render_3d.py describes it in scene.json. World: x right and y up as in KiCad's window, the board's top left corner at (0, 0), its underside at z = 0; 1 unit is 1 mm."""
import json, math, os, sys, time
import bpy, bmesh
from mathutils import Matrix, Vector
S = json.load(open(sys.argv[sys.argv.index("--") + 1])); W, H = S["size"]; T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, rgb, rough, metal=0.0, **more):
    """rgb as it looks on a screen, 0 to 255."""
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    lin = [(v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in rgb]
    b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for k, v in more.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m


MAT = dict(yellow=material("yellow", (244, 196, 20), 0.42), green=material("green", (38, 142, 74), 0.45), black=material("black", (24, 24, 26), 0.42), white=material("white", (236, 236, 232), 0.5),
           gold=material("gold", (232, 188, 104), 0.22, 1.0), tin=material("tin", (205, 206, 208), 0.27, 1.0), steel=material("steel", (158, 160, 165), 0.38, 1.0), chip=material("chip", (30, 30, 33), 0.5), mark=material("mark", (150, 152, 155), 0.6),
           lens=material("lens", (238, 236, 220), 0.12, Transmission_Weight=0.35), ceramic=material("ceramic", (232, 229, 220), 0.35), ferrite=material("ferrite", (58, 58, 62), 0.55),
           silicon=material("silicon", (46, 48, 56), 0.18), laminate=material("laminate", (150, 146, 96), 0.7), brown=material("brown", (158, 122, 92), 0.45), beige=material("beige", (222, 214, 196), 0.5))


def surface(side):
    """The board's face from its three pictures, laid on by the place in millimetres."""
    m = bpy.data.materials.new("face " + side); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; link = nt.links.new
    co = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); link(co.outputs["Object"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (1 / W, 1 / H, 1); mp.inputs["Location"].default_value = (0, 1, 0)

    def pic(name, colour):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(os.path.join(S["work"], "%s_%s.png" % (side, name))); n.extension = "EXTEND"
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"; link(mp.outputs["Vector"], n.inputs["Vector"]); return n
    link(pic("colour", True).outputs["Color"], b.inputs["Base Color"])
    sp = nt.nodes.new("ShaderNodeSeparateColor"); link(pic("finish", False).outputs["Color"], sp.inputs["Color"])
    link(sp.outputs["Red"], b.inputs["Metallic"]); link(sp.outputs["Green"], b.inputs["Roughness"])
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.6; bu.inputs["Distance"].default_value = 0.05
    link(pic("height", False).outputs["Color"], bu.inputs["Height"]); link(bu.outputs["Normal"], b.inputs["Normal"])
    return m


def board():
    """A slab with round corners of 3 mm and its five holes; each face its own material."""
    bm = bmesh.new(); r, pts = 3.0, []
    for cx, cy, a in ((W - r, -r, 0), (r, -r, 90), (r, r - H, 180), (W - r, r - H, 270)):
        pts += [(cx + r * math.cos(math.radians(a + k * 7.5)), cy + r * math.sin(math.radians(a + k * 7.5))) for k in range(13)]
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    up = bmesh.ops.extrude_face_region(bm, geom=[f]); bmesh.ops.translate(bm, vec=(0, 0, S["thick"]), verts=[v for v in up["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("board"); bm.to_mesh(me); o = bpy.data.objects.new("board", me); scene.collection.objects.link(o)
    for x, y in S["holes"]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.6, depth=9, location=(x, y, 0)); c = bpy.context.active_object
        mo = o.modifiers.new("hole", "BOOLEAN"); mo.object = c; mo.operation = "DIFFERENCE"; mo.solver = "EXACT"; c.hide_render = True
    dg = bpy.context.evaluated_depsgraph_get(); me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me2
    me2.materials.clear()
    for m in (surface("F"), surface("B"), MAT["laminate"]):
        me2.materials.append(m)
    for p in me2.polygons:
        p.material_index = 0 if p.normal.z > 0.9 else 1 if p.normal.z < -0.9 else 2


def bodies():
    """The connectors and chips built from their drawings, each at its footprint."""
    mesh = {}
    for f in sorted(os.listdir(os.path.join(S["work"], "bodies"))):
        name, mat, _ = f.rsplit(".", 2)
        before = set(bpy.data.objects); bpy.ops.wm.stl_import(filepath=os.path.join(S["work"], "bodies", f)); o = (set(bpy.data.objects) - before).pop()
        bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32))
        me = o.data; me.materials.clear(); me.materials.append(MAT[mat]); mesh.setdefault(name, []).append(me)
        o.hide_render = True
    missing = {p["body"] for p in S["put"]} - set(mesh); assert not missing, missing
    for p in S["put"]:
        for me in mesh[p["body"]]:
            o = bpy.data.objects.new(p["body"], me); scene.collection.objects.link(o)
            o.matrix_world = Matrix.Translation((*p["at"], S["thick"])) @ Matrix.Rotation(math.radians(p["turn"]), 4, "Z")


def joints():
    """Solder at every plated hole that holds a pin: a hollow cone from the pad's rim to the pin, below; above, the pad's own solder is in the surface."""
    bm = bmesh.new(); n = 28
    for x, y, a, w, h, dw, dh in S["joints"]:
        turn = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(a), 4, "Z"); ring = []
        for k, z in ((0.0, 0.0), (0.45, -0.22), (0.75, -0.6), (0.92, -1.1), (0.97, -1.35)):
            rw, rh = (w * 0.97 * (1 - k) + dw * 0.86 * k) / 2, (h * 0.97 * (1 - k) + dh * 0.86 * k) / 2; r = min(rw, rh); pts = []
            for i in range(n):                                            # a stadium: the pad's shape, and the slot's
                t = 2 * math.pi * (i + 0.5) / n; c, s_ = math.cos(t), math.sin(t)
                pts.append(bm.verts.new(turn @ Vector((r * c + math.copysign(rw - r, c), r * s_ + math.copysign(rh - r, s_), z))))
            ring.append(pts)
        for a_, b_ in zip(ring, ring[1:]):
            for i in range(n):
                bm.faces.new((a_[i], a_[(i + 1) % n], b_[(i + 1) % n], b_[i]))
        bm.faces.new(ring[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("joints"); bm.to_mesh(me); me.materials.append(MAT["tin"])
    for p in me.polygons:
        p.use_smooth = True
    scene.collection.objects.link(bpy.data.objects.new("joints", me))


def parts():
    """KiCad's models. Its file is in metres; its materials are colours only, so each is given the stuff it stands for."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(S["work"], "parts.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new("parts", None); scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.scale = (1000, 1000, 1000)
    bpy.context.view_layer.update()
    ends = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    print("NOTE KiCad's models lie x %.1f to %.1f, y %.1f to %.1f, z %.1f to %.1f mm" % tuple(f(e[k] for e in ends) for k in range(3) for f in (min, max)))
    for m in {s.material for o in new if o.type == "MESH" for s in o.material_slots if s.material}:
        b = m.node_tree.nodes["Principled BSDF"]; r, g, bl, _ = b.inputs["Base Color"].default_value; hi, lo = max(r, g, bl), min(r, g, bl)
        kind = "tin" if hi > 0.6 and hi - lo < 0.27 else "steel" if 0.2 < hi < 0.25 and hi - lo < 0.03 else "gold" if r > 0.6 and bl < 0.3 else "chip" if hi < 0.07 else "brown" if r > 1.7 * bl and hi < 0.2 else "beige" if 0.3 < hi < 0.5 and hi - lo < 0.15 else None
        print("NOTE %s %.3f %.3f %.3f -> %s" % (m.name, r, g, bl, kind))
        if kind:
            q = MAT[kind].node_tree.nodes["Principled BSDF"]
            for k in ("Base Color", "Roughness", "Metallic"):
                b.inputs[k].default_value = q.inputs[k].default_value
        else:
            b.inputs["Metallic"].default_value = 0; b.inputs["Roughness"].default_value = 0.45
        m["kind"] = kind or ""
    n = 0
    sockets = {o.data: o for o in new if o.type == "MESH" and max(o.dimensions) > 12 and any(s.material and s.material.get("kind") == "steel" for s in o.material_slots)}
    for me, o in sockets.items():                                        # and that insulator reaches 2.3 mm behind the pins, over the print "5V 2A"; the DS1095 ends 1.0 mm behind them
        back, inv = max((o.matrix_world @ Vector(c)).y for c in o.bound_box), o.matrix_world.inverted()
        cut = S["usb_a_back"]
        assert 0.5 < back - cut < 2, (back, cut)
        bm = bmesh.new(); bm.from_mesh(me)
        got = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=inv @ Vector((0, cut, 0)), plane_no=(inv.to_3x3() @ Vector((0, 1, 0))).normalized(), clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in got["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]); bm.to_mesh(me); bm.free()
    print("NOTE %d kinds of USB-A socket cut to the ordered part's depth" % len(sockets))
    for me in sockets:
        for k, m in enumerate(me.materials):                             # KiCad's USB-A socket has a black insulator; the one ordered (DS1095-W...) a white one
            if m.get("kind") == "chip":
                me.materials[k] = MAT["white"]; n += 1
    print("NOTE %d insulators of USB-A sockets made white" % n)


def light(at, target, size, power, rgb=(1, 1, 1)):
    d = bpy.data.lights.new("light", "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = size; d.energy = power; d.color = rgb
    o = bpy.data.objects.new("light", d); scene.collection.objects.link(o); o.location = at
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler(); return o


def room():
    mid = (W / 2, -H / 2, 0)
    made = [light((-160, -10, 430), mid, (260, 260), 3.4e6, (1, 0.98, 0.95)), light((60, -420, 240), mid, (320, 160), 9.0e5), light((480, -120, 260), mid, (200, 200), 1.1e6, (0.94, 0.97, 1))]
    w = bpy.data.worlds.new("world"); scene.world = w; w.use_nodes = True; n = w.node_tree.nodes["Background"]
    n.inputs["Color"].default_value = (0.86, 0.9, 1, 1); n.inputs["Strength"].default_value = 0.35
    bpy.ops.mesh.primitive_plane_add(size=1600, location=(W / 2, -H / 2, -4.2)); g = bpy.context.active_object; g.is_shadow_catcher = True
    return made, g


def shoot(v, lights, ground):
    cd = bpy.data.cameras.new("camera"); cam = bpy.data.objects.new("camera", cd); scene.collection.objects.link(cam); scene.camera = cam
    a, e = math.radians(v["round"]), math.radians(v["up"]); d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))); at = Vector(v["target"])
    if v["lens"]:
        cd.lens = v["lens"]; far = v["width"] * cd.lens / cd.sensor_width
    else:
        cd.type = "ORTHO"; cd.ortho_scale = v["width"]; far = 400
    cam.location = at + d * far; cd.clip_end = 5000; cd.clip_start = 1
    if abs(v["up"]) == 90:                                               # straight on: the board's upper edge up; from below it is mirrored, as when it is turned over
        cam.matrix_world = Matrix.Translation(cam.location) @ (Matrix.Identity(4) if v["up"] > 0 else Matrix.Rotation(math.pi, 4, "Y"))
    else:
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    ground.hide_render = abs(v["up"]) == 90
    sign = -1 if v["up"] < 0 else 1
    for o, z in lights:                                                  # for the underside the lamps go below
        p = Vector((o.location.x, o.location.y, sign * z)); o.location = p; o.rotation_euler = (Vector((W / 2, -H / 2, 0)) - p).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = v["size"]; scene.render.resolution_percentage = int(100 * v["scale"])
    scene.render.filepath = v["out"]; bpy.ops.render.render(write_still=True)
    print("NOTE %s after %.0f s" % (os.path.basename(v["out"]), time.time() - T0)); print("RENDERED", v["out"], flush=True)


board(); bodies(); joints(); parts(); lamps, floor = room()
print("NOTE scene ready after %.0f s" % (time.time() - T0))
r = scene.render; r.engine = "CYCLES"; r.film_transparent = True; r.threads_mode = "FIXED"; r.threads = S["threads"]; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"
c = scene.cycles; c.device = "CPU"; c.samples = S["samples"]; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02; c.use_denoising = True; c.max_bounces = 8
scene.view_settings.view_transform = "Khronos PBR Neutral"
r.use_persistent_data = True
lamps = [(o, o.location.z) for o in lamps]
for v in S["views"]:
    shoot(v, lamps, floor)
