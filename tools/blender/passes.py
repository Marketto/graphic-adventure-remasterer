"""Passes of the model for `gfx drape`, one file per view and pose. Run it with a Python that has bpy, or: blender -b -P passes.py -- <args>

  passes.py body.npz walk.npz views.json <out> [--only side:0,12 front:3]

body.npz   V (n,3) vertices at rest, x forward, y left, z up, floor at 0; fl (faces) corners of each face; fi corners; own (n,) piece of each vertex; pieces (names)
walk.npz   V (frames,n,3): the same vertices in every pose
views.json {"size": [576, 1040], "scale": 1.0, "middle": 720, "views": {"side": {"yaw": 0, "pitch": 4, "shift": 50}, "front": {"yaw": 90, "pitch": 6}, "back": {"yaw": -90, "pitch": 6}}}
           size: of the drawings (multiples of 16); scale: pixels of the drawing for one unit; middle: height at the centre; shift: sideways, for quiffs and long steps
Out: <view>-<NN>.npz at twice the size: piece, rest (16 bit between lo and hi), normal (towards the camera, 8 bit), depth (units), pieces."""
import json
import math
import os
import sys
import tempfile

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
body, walk, views, out = args[:4]
only = [a.split(":") for a in args[5:]] if len(args) > 4 else None
os.makedirs(out, exist_ok=True)
with open(views, encoding="utf-8") as f:
    J = json.load(f)
B, A = np.load(body, allow_pickle=False), np.load(walk, allow_pickle=False)["V"]
U = .01                                                                                       # Blender likes small numbers
V0, own, pieces = B["V"].astype(np.float32), B["own"].astype(int), [str(x) for x in B["pieces"]]
lo, hi = V0.min(0), V0.max(0)
w, h = (2 * x for x in J["size"])
tall = h / 2 / J.get("scale", 1.)                                                              # units seen from top to bottom
bpy.ops.wm.read_factory_settings(use_empty=True)
sc, me = bpy.context.scene, bpy.data.meshes.new("body")
me.vertices.add(len(V0))
me.loops.add(len(B["fi"]))
me.polygons.add(len(B["fl"]))
me.loops.foreach_set("vertex_index", B["fi"])
me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(B["fl"])[:-1]])
me.vertices.foreach_set("co", (A[0] * U).astype(np.float32).ravel())
me.update()
me.validate()
me.polygons.foreach_set("use_smooth", np.ones(len(B["fl"]), bool))
ob = bpy.data.objects.new("body", me)
sc.collection.objects.link(ob)
for name, c in (("rest", (V0 - lo) / (hi - lo)), ("piece", np.repeat((own[:, None] + 1) / 256, 3, 1))):
    a = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[c, np.ones(len(V0))].astype(np.float32).ravel())


def material(kind):
    m = bpy.data.materials.new(kind)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    e, o = new("ShaderNodeEmission"), new("ShaderNodeOutputMaterial")
    link(e.outputs[0], o.inputs[0])
    if kind == "normal":
        g, x, k = new("ShaderNodeNewGeometry"), new("ShaderNodeVectorTransform"), new("ShaderNodeVectorMath")
        x.vector_type, x.convert_from, x.convert_to, k.operation = "NORMAL", "WORLD", "CAMERA", "MULTIPLY_ADD"
        k.inputs[1].default_value = k.inputs[2].default_value = (.5, .5, .5)
        link(g.outputs["Normal"], x.inputs[0])
        link(x.outputs[0], k.inputs[0])
        link(k.outputs[0], e.inputs[0])
    elif kind == "depth":
        z, q = new("ShaderNodeCameraData"), new("ShaderNodeMapRange")
        q.inputs[1].default_value, q.inputs[2].default_value = 90, 110
        link(z.outputs["View Z Depth"], q.inputs[0])
        link(q.outputs[0], e.inputs[0])
    else:
        a = new("ShaderNodeAttribute")
        a.attribute_name = kind
        link(a.outputs["Color"], e.inputs[0])
    return m


M = {k: material(k) for k in ("normal", "rest", "piece", "depth")}
me.materials.append(M["normal"])
ca = bpy.data.cameras.new("camera")
co = bpy.data.objects.new("camera", ca)
sc.collection.objects.link(co)
ca.type, ca.clip_end, ca.sensor_fit, ca.ortho_scale, sc.camera = "ORTHO", 500, "VERTICAL", tall * U, co
r = sc.render
r.engine, r.film_transparent, r.use_persistent_data, r.dither_intensity = "CYCLES", True, True, 0
sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces, sc.cycles.pixel_filter_type, sc.cycles.filter_width = 1, False, 0, "BOX", .01
sc.view_settings.view_transform = "Raw"
r.image_settings.color_mode, r.image_settings.color_depth, r.image_settings.compression = "RGBA", "16", 10
r.resolution_x, r.resolution_y = w, h
r.threads_mode, r.threads = "FIXED", int(os.environ.get("THREADS", "4"))
work = tempfile.TemporaryDirectory()
tmp = os.path.join(work.name, "p.png")


def shot(kind):
    me.materials[0] = M[kind]
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp, check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1]


TOWARDS = np.array((1, 1, -1), np.float32)                                                      # Cycles looks along +z here: turned so that + is towards the camera
want = [(v, int(i)) for v, l in only for i in l.split(",")] if only else [(v, i) for v in J["views"] for i in range(len(A))]
for v, i in want:
    q = J["views"][v]
    me.vertices.foreach_set("co", (A[i] * U).astype(np.float32).ravel())
    me.update()
    y, a = math.radians(q.get("yaw", 0)), math.radians(q.get("pitch", 0))
    d = np.array([math.sin(y) * math.cos(a), -math.cos(y) * math.cos(a), math.sin(a)])
    right = np.array([math.cos(y), math.sin(y), 0])
    co.location = tuple(d * 100 + right * q.get("shift", 0) * U + [0, 0, J.get("middle", tall / 2) * U])
    co.rotation_euler = (math.pi / 2 - a, 0, y)
    p = {k: shot(k) for k in M}
    seen = p["piece"][..., 3] > .5
    np.savez_compressed(os.path.join(out, f"{v}-{i:02d}.npz"), piece=(np.round(p["piece"][..., 0] * 256) * seen).astype(np.uint8), rest=np.round(p["rest"][..., :3] * 65535 * seen[..., None]).astype(np.uint16),
                        lo=lo, hi=hi, normal=np.round((p["normal"][..., :3] * 2 - 1) * TOWARDS * 127 * seen[..., None]).clip(-127, 127).astype(np.int8), depth=((p["depth"][..., 0] * 20 + 90) / U * seen).astype(np.float32), pieces=np.array(pieces))
    print("pass", v, i, flush=True)
