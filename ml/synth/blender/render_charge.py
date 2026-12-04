"""Blender renders for model 2 (charge_reader): power banks and power stations with an LED strip or a
percentage display, in daylight, a dark room or under a flashlight (T-084).

Everything is procedural (boxes with bevels, emission shaders) and the only fonts are the SIL OFL
fonts from ml/synth/fonts.py, so no model or texture of unknown license is used.

Run with Blender 4.3 (path from NEEDS_DENIS N-11), one process per index range:

    blender.exe --background --factory-startup --python ml/synth/blender/render_charge.py -- \
        --out data/synth/blender_v1/frames --seed 20261204 --start 0 --count 200

Every frame i is built from random.Random(seed * 1_000_003 + i) only, so any frame can be
re-rendered alone. Output: frames/<i:05d>.png and one JSON line per frame in
frames/labels_<start>.jsonl with the indicator box projected to pixels:
    led:     strip_bbox, n_segments, n_lit, total_visible, layout, led_color
    display: display_bbox, text (as the model reads it: "85%" or "85"), display_type
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))  # for synth.blender.labels (pure Python, shared with the tests)

FONTS = ROOT / "data" / "fonts"
W, H = 480, 360

BODY_COLORS = [(0.02, 0.02, 0.02), (0.08, 0.08, 0.09), (0.25, 0.26, 0.28), (0.8, 0.8, 0.78),
               (0.92, 0.92, 0.9), (0.12, 0.2, 0.35), (0.55, 0.5, 0.42), (0.6, 0.62, 0.65)]
LED_COLORS = {"blue": (0.1, 0.35, 1.0), "white": (1.0, 1.0, 1.0), "green": (0.1, 1.0, 0.25),
              "red": (1.0, 0.08, 0.05)}
SCREEN_STYLES = [  # name, background colour, text colour, text emission
    ("lcd_dark", (0.01, 0.01, 0.012), (0.9, 0.95, 1.0), 4.0),
    ("lcd_cyan", (0.005, 0.02, 0.03), (0.2, 0.9, 1.0), 4.0),
    ("lcd_green", (0.01, 0.02, 0.01), (0.3, 1.0, 0.4), 4.0),
    ("lcd_grey", (0.42, 0.46, 0.4), (0.02, 0.02, 0.02), 0.0),  # reflective LCD, dark digits
    ("oled_white", (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), 6.0),
]


def args_after_dashes() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--display-fraction", type=float, default=0.4)
    return ap.parse_args(argv)


# ------------------------------------------------------------------ scene helpers

def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def material(name: str, color, roughness: float = 0.5, emission=None, strength: float = 0.0, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


def box(name: str, size, location, mat, bevel: float = 0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 4
    ob.data.materials.append(mat)
    return ob


def cylinder(name: str, radius: float, depth: float, location, mat):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=location, rotation=(math.pi / 2, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    return ob


def text(name: str, body: str, font_path: Path, size: float, location, mat):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.font = bpy.data.fonts.load(str(font_path), check_existing=True)
    curve.size = size
    curve.align_x = "RIGHT"
    curve.align_y = "CENTER"
    curve.extrude = 0.0002
    ob = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(ob)
    ob.location = location
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.data.materials.append(mat)
    return ob


def bbox_px(objects, cam) -> list[int] | None:
    """Axis-aligned pixel box of the objects' world-space bounding boxes as the camera sees them."""
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for ob in objects:
        ev = ob.evaluated_get(depsgraph)
        for corner in ev.bound_box:
            p = world_to_camera_view(scene, cam, ev.matrix_world @ Vector(corner))
            if p.z <= 0:
                return None
            xs.append(p.x * W)
            ys.append((1.0 - p.y) * H)
    x0, x1 = max(0.0, min(xs)), min(float(W), max(xs))
    y0, y1 = max(0.0, min(ys)), min(float(H), max(ys))
    if x1 - x0 < 8 or y1 - y0 < 4:
        return None
    return [round(x0), round(y0), round(x1 - x0), round(y1 - y0)]


# ------------------------------------------------------------------ one frame

def build_frame(rng: random.Random, display_fraction: float) -> tuple[dict, list]:
    device = "power_station" if rng.random() < 0.45 else "powerbank"
    if device == "powerbank":
        bw, bh, bd = rng.uniform(0.07, 0.10), rng.uniform(0.13, 0.17), rng.uniform(0.014, 0.03)  # width, height, depth
    else:
        bw, bh, bd = rng.uniform(0.22, 0.34), rng.uniform(0.16, 0.26), rng.uniform(0.14, 0.22)
    body_col = rng.choice(BODY_COLORS)
    box("body", (bw, bd, bh), (0, 0, bh / 2), material("body", body_col, rng.uniform(0.25, 0.8)),
               bevel=min(bw, bh, bd) * rng.uniform(0.08, 0.25))
    front = -bd / 2 - 0.0004  # the face that looks at -Y
    # ports: dark insets
    port_mat = material("port", (0.01, 0.01, 0.01), 0.6)
    for k in range(rng.randint(1, 4)):
        pw = rng.uniform(0.008, 0.016)
        box(f"port{k}", (pw, 0.002, pw * 0.35), (-bw / 2 + 0.015 + k * (pw + 0.006), front, bh * 0.12), port_mat)

    label: dict = {"device_class": device}
    targets = []
    if rng.random() < display_fraction:
        style, bg, fg, strength = rng.choice(SCREEN_STYLES)
        sw = min(bw * rng.uniform(0.45, 0.7), 0.16)
        sh = sw * rng.uniform(0.35, 0.6)
        cz = bh * rng.uniform(0.5, 0.72)
        screen = box("screen", (sw, 0.001, sh), (0, front - 0.0002, cz), material("screen", bg, 0.15, bg, 0.3))
        value = rng.choice([rng.randint(0, 100), rng.randint(5, 99), rng.randint(10, 100)])
        seven = rng.random() < 0.6
        font = FONTS / (rng.choice(["DSEG7Classic-Bold.ttf", "DSEG7Classic-Regular.ttf", "DSEG7Modern-Bold.ttf"])
                        if seven else rng.choice(["Inter.ttf", "Roboto.ttf", "NotoSans.ttf", "Manrope.ttf"]))
        tmat = material("digits", fg, 0.3, fg, strength)
        size = sh * rng.uniform(0.55, 0.75)
        with_pct = rng.random() < 0.7
        x_right = sw / 2 - sw * (0.2 if with_pct else 0.08)
        digits = text("digits", str(value), font, size, (x_right, front - 0.0006, cz), tmat)
        parts = [digits]
        if with_pct:  # the percent sign in a plain font: seven-segment fonts have no % glyph
            pct = text("pct", "%", FONTS / "Inter.ttf", size * 0.6, (sw / 2 - sw * 0.04, front - 0.0006, cz), tmat)
            parts.append(pct)
        label.update(kind="display", text=f"{value}%" if with_pct else str(value),
                     display_type="seven_segment" if seven else ("oled" if style.startswith("oled") else "lcd_dot"),
                     screen_style=style)
        targets = parts
        box_objects = [screen]
    else:
        n = rng.randint(2, 5)
        lit = rng.randint(0, n)
        layout = rng.choice(["dots", "bars"])
        color_name = rng.choice(list(LED_COLORS))
        col = LED_COLORS[color_name]
        pitch = rng.uniform(0.006, 0.012) if layout == "dots" else rng.uniform(0.008, 0.016)
        cz = bh * rng.uniform(0.25, 0.75)
        x0 = -(n - 1) * pitch / 2
        on_mat = material("led_on", col, 0.3, col, rng.uniform(3.0, 12.0))
        off_dim = rng.uniform(0.02, 0.25)
        off_mat = material("led_off", tuple(off_dim * c + 0.03 for c in (1, 1, 1)), 0.4)
        segs = []
        for k in range(n):
            loc = (x0 + k * pitch, front - 0.0003, cz)
            mat = on_mat if k < lit else off_mat
            if layout == "dots":
                segs.append(cylinder(f"seg{k}", pitch * rng.uniform(0.18, 0.3), 0.001, loc, mat))
            else:
                segs.append(box(f"seg{k}", (pitch * 0.7, 0.001, pitch * 0.28), loc, mat))
        label.update(kind="led", n_segments=n, n_lit=lit, layout=layout, led_color=color_name)
        targets = segs
        box_objects = segs

    # table and wall
    table_col = rng.choice([(0.35, 0.22, 0.12), (0.6, 0.6, 0.58), (0.15, 0.15, 0.16), (0.8, 0.78, 0.72)])
    box("table", (3, 3, 0.02), (0, 0, -0.01), material("table", table_col, rng.uniform(0.3, 0.9)))
    box("wall", (3, 0.02, 2), (0, 0.9, 1.0), material("wall", rng.choice([(0.8, 0.8, 0.78), (0.5, 0.55, 0.6)]), 0.9))

    # lighting
    lighting = rng.choices(["day", "dark", "flashlight"], weights=[0.5, 0.25, 0.25])[0]
    if lighting == "dark" and label["kind"] == "led" and label["n_lit"] == 0:
        # A dark room with no lit light is a black frame: nothing in it shows how many lights there
        # are, so such a label cannot be learned. Light it with the flashlight instead.
        lighting = "flashlight"
    world = bpy.context.scene.world or bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    if lighting == "day":
        bg.inputs["Strength"].default_value = rng.uniform(0.4, 1.0)
        bg.inputs["Color"].default_value = (0.8, 0.85, 0.9, 1)
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy = rng.uniform(1.5, 4.0)
        so = bpy.data.objects.new("sun", sun)
        bpy.context.collection.objects.link(so)
        so.rotation_euler = Euler((math.radians(rng.uniform(20, 60)), 0, math.radians(rng.uniform(-60, 60))))
    else:
        bg.inputs["Strength"].default_value = rng.uniform(0.0, 0.01)
        bg.inputs["Color"].default_value = (0.5, 0.5, 0.55, 1)
        if lighting == "flashlight":
            spot = bpy.data.lights.new("torch", "SPOT")
            spot.energy = rng.uniform(5.0, 25.0)
            spot.spot_size = math.radians(rng.uniform(25, 45))
            spot.color = (1.0, 0.95, 0.85)
            targets_center = Vector((0, front, cz))
            to = bpy.data.objects.new("torch", spot)
            bpy.context.collection.objects.link(to)
            offset = Vector((rng.uniform(-0.1, 0.1), -rng.uniform(0.25, 0.5), rng.uniform(0.0, 0.15)))
            to.location = targets_center + offset
            to.rotation_euler = (targets_center - to.location).to_track_quat("-Z", "Y").to_euler()

    # camera aimed at the indicator, a little off-axis, like a hand-held phone
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = rng.uniform(28, 50)
    cam_data.clip_start = 0.002  # close-ups of a power bank LED strip sit a few cm from the lens
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    aim = Vector((0, front, cz))
    width_target = (bw * 0.6) if label["kind"] == "display" else max(0.03, pitch * (n + 1))
    dist = width_target * cam_data.lens / 36.0 * rng.uniform(1.8, 3.5)
    yaw, pitch_a = math.radians(rng.uniform(-28, 28)), math.radians(rng.uniform(-10, 25))
    back = -dist * math.cos(yaw) * math.cos(pitch_a)
    cam.location = aim + Vector((dist * math.sin(yaw), back, dist * math.sin(pitch_a)))
    q = (aim - cam.location).to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    cam.rotation_euler.rotate_axis("Z", math.radians(rng.uniform(-6, 6)))
    bpy.context.scene.camera = cam

    bb = bbox_px(box_objects, cam)
    if label["kind"] == "led":
        # can the total be read from the picture: ml/synth/blender/labels.py (T-084 review)
        from synth.blender.labels import total_visible

        label["total_visible"] = total_visible(lit, n, lighting, off_dim)
        label["off_dim"] = round(off_dim, 4)
        label["strip_bbox"] = bb
    else:
        label["display_bbox"] = bb
    label["lighting"] = lighting
    return label, targets


def render(path: Path, samples: int) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    # Small diffuse scenes: a few bounces are enough and keep CPU renders at a few seconds a frame.
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 0
    sc.cycles.volume_bounces = 0
    sc.cycles.use_adaptive_sampling = True
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(path)
    sc.view_settings.view_transform = "AgX"
    bpy.ops.render.render(write_still=True)


def main() -> None:
    a = args_after_dashes()
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    labels_path = out / f"labels_{a.start:05d}.jsonl"
    # world_to_camera_view maps through the scene's render frame, so the 480x360 frame has to be
    # set before the first bbox_px; otherwise the first frame of every run is measured in the
    # factory 1920x1080 frame and gets a taller strip/display box than the picture (T-084 check).
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    done = set()
    if labels_path.exists():
        done = {json.loads(line)["index"] for line in labels_path.read_text(encoding="utf-8").splitlines() if line}
    with labels_path.open("a", encoding="utf-8") as fh:
        for i in range(a.start, a.start + a.count):
            if i in done:
                continue
            rng = random.Random(a.seed * 1_000_003 + i)
            clear_scene()
            label, _ = build_frame(rng, a.display_fraction)
            name = f"{i:05d}.png"
            render(out / name, a.samples)
            label.update(index=i, file=name, seed=a.seed, blender=bpy.app.version_string)
            fh.write(json.dumps(label, ensure_ascii=False) + "\n")
            fh.flush()
            value = label.get("text", label.get("n_lit"))
            bbox = label.get("strip_bbox") or label.get("display_bbox")
            print(f"frame {i} {label['kind']} {value} bbox {bbox}")


if __name__ == "__main__":
    main()
