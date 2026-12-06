import json
import math
import os
import sys
import bpy

def frame_range():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    start = end = None
    for i, a in enumerate(args):
        if a == "--frames-from":
            start = int(args[i + 1])
        elif a == "--frames-to":
            end = int(args[i + 1])
    return start, end


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_emission_material(name, color, strength=4.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new(type="ShaderNodeOutputMaterial")
    em = nodes.new(type="ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat

def create_sphere(name, location, radius, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    return obj

def create_beam(name, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.06, depth=1.0, location=(0, 0, 0), rotation=(0, math.pi / 2, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    return obj

def create_ring(name, location, radius, material):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius,
        minor_radius=0.04,
        major_segments=48,
        minor_segments=16,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    return obj
def create_text(name, body, location, size, material):
    bpy.ops.object.text_add(location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.materials.append(material)
    return obj

def attach_overlay_text(obj, camera, local_location):
    """Parent text to the camera so it stays flat and fully on screen."""
    obj.parent = camera
    obj.location = local_location
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)


def wrap_caption(text, max_chars=46):
    words = text.split()
    lines = []
    cur = []
    for w in words:
        if sum(len(x) for x in cur) + len(cur) + len(w) > max_chars and cur:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines[:4])


# Ten distinct visual presets, one per scene.
PRESETS = [
    {"cam": (0.0, -10.0, 0.6), "rot": (1.52, 0.0, 0.0), "sep": 2.4, "bob": 0.35, "speed": 0.5, "beam": True, "nodes": False, "bg": (0.01, 0.015, 0.04)},
    {"cam": (6.0, -6.0, 2.2), "rot": (1.35, 0.0, 0.95), "sep": 3.2, "bob": 0.25, "speed": 0.7, "beam": True, "nodes": False, "bg": (0.02, 0.01, 0.05)},
    {"cam": (-6.0, -5.0, 2.8), "rot": (1.25, 0.0, -1.0), "sep": 2.0, "bob": 0.4, "speed": 0.4, "beam": True, "nodes": False, "bg": (0.015, 0.02, 0.045)},
    {"cam": (0.0, 0.0, 11.0), "rot": (0.0, 0.0, 0.0), "sep": 4.0, "bob": 0.15, "speed": 0.9, "beam": True, "nodes": False, "bg": (0.005, 0.01, 0.03)},
    {"cam": (8.0, 0.0, 1.0), "rot": (1.55, 0.0, 1.57), "sep": 2.6, "bob": 0.3, "speed": 0.6, "beam": True, "nodes": False, "bg": (0.02, 0.018, 0.04)},
    {"cam": (0.0, -9.0, 0.5), "rot": (1.5, 0.0, 0.0), "sep": 2.2, "bob": 0.2, "speed": 0.55, "beam": True, "nodes": True, "bg": (0.01, 0.02, 0.05)},
    {"cam": (-7.0, -4.0, 3.0), "rot": (1.2, 0.0, -1.1), "sep": 3.0, "bob": 0.35, "speed": 0.8, "beam": True, "nodes": True, "bg": (0.018, 0.012, 0.045)},
    {"cam": (0.0, -8.0, 4.0), "rot": (1.1, 0.0, 0.0), "sep": 2.8, "bob": 0.25, "speed": 0.45, "beam": False, "nodes": True, "bg": (0.012, 0.018, 0.04)},
    {"cam": (5.0, -7.0, 2.0), "rot": (1.3, 0.0, 0.8), "sep": 3.4, "bob": 0.3, "speed": 0.65, "beam": True, "nodes": False, "bg": (0.016, 0.014, 0.042)},
    {"cam": (0.0, -10.5, 0.8), "rot": (1.52, 0.0, 0.0), "sep": 2.3, "bob": 0.3, "speed": 0.5, "beam": True, "nodes": False, "bg": (0.01, 0.015, 0.035)},
    ]

def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    manifest_path = os.path.join(repo_root, "src", "manifest.json")
    out_dir = os.path.join(repo_root, "public", "video")
    frames_dir = os.path.join(out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    frame_pattern = os.path.join(frames_dir, "frame_")

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    fps = int(manifest.get("fps", 30))
    total_frames = int(manifest.get("totalFrames", 2800))
    scenes = manifest.get("scenes", [])

    clear_scene()
    scene = bpy.context.scene

    # World background
    world = bpy.data.worlds.new("QuantumWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.01, 0.015, 0.035, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    # Camera
    cam_data = bpy.data.cameras.new("MainCamera")
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -10.0, 0.6)
    cam_obj.rotation_euler = (1.52, 0.0, 0.0)
    scene.camera = cam_obj

    # Materials
    mat_cyan = make_emission_material("CyanParticle", (0.1, 0.85, 1.0), strength=6.0)
    mat_magenta = make_emission_material("MagentaParticle", (1.0, 0.25, 0.8), strength=6.0)
    mat_beam = make_emission_material("EntangleBeam", (0.6, 0.5, 1.0), strength=3.5)
    mat_ring = make_emission_material("OrbitRing", (0.25, 0.65, 0.95), strength=2.5)
    mat_star = make_emission_material("StarMat", (0.75, 0.85, 1.0), strength=1.8)
    mat_text = make_emission_material("CaptionText", (0.95, 0.97, 1.0), strength=2.8)
    mat_title = make_emission_material("TitleText", (0.45, 0.92, 1.0), strength=3.2)
    mat_node = make_emission_material("NetworkNode", (0.2, 1.0, 0.6), strength=4.0)

    # Background stars
    for i in range(40):
        angle = i * 2.39996
        dist = 4.0 + (i % 8) * 1.0
        x = math.cos(angle) * dist * 1.6
        z = math.sin(angle) * dist * 0.9 + 0.5
        y = 4.0 + (i % 6) * 1.4
        create_sphere(f"Star_{i}", (x, y, z), 0.04 + (i % 3) * 0.02, mat_star)

    # Two entangled particles + rings + connecting beam
    p1 = create_sphere("Particle_A", (-2.2, 0.0, 0.8), 0.6, mat_cyan)
    p2 = create_sphere("Particle_B", (2.2, 0.0, 0.8), 0.6, mat_magenta)
    r1 = create_ring("Ring_A", (-2.2, 0.0, 0.8), 1.0, mat_ring)
    r2 = create_ring("Ring_B", (2.2, 0.0, 0.8), 1.0, mat_ring)
    beam = create_beam("EntangleBeam", mat_beam)

    # Network nodes (shown in selected scenes)
    nodes = []
    for i in range(8):
        ang = i * (2 * math.pi / 8)
        n = create_sphere(f"Node_{i}", (math.cos(ang) * 3.6, 1.5, math.sin(ang) * 3.6 + 0.5), 0.18, mat_node)
        nodes.append(n)

    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 0.0), 0.19, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, 0.0), 0.115, mat_text)
    attach_overlay_text(title_obj, cam_obj, (0.0, 0.85, -5.0))
    attach_overlay_text(caption_obj, cam_obj, (0.0, -0.62, -5.0))

    # Frame -> scene mapping
    frame_ranges = []
    cur_frame = 1
    for idx, sc in enumerate(scenes):
        sc_frames = int(sc["frames"])
        start_f = cur_frame
        end_f = cur_frame + sc_frames - 1
        frame_ranges.append((start_f, end_f, idx, sc))
        cur_frame += sc_frames

    def scene_index_for_frame(f):
        for start_f, end_f, idx, sc in frame_ranges:
            if start_f <= f <= end_f:
                return idx
        return len(scenes) - 1

    # Keyframe animation every 4 frames
    for f in range(1, total_frames + 1, 4):
        t = (f - 1) / fps
        idx = scene_index_for_frame(f)
        preset = PRESETS[idx % len(PRESETS)]

        sep = preset["sep"] + 0.5 * math.sin(t * preset["speed"])
        bob_a = 0.8 + preset["bob"] * math.sin(t * 1.9)
        bob_b = 0.8 - preset["bob"] * math.sin(t * 1.9)

        p1.location = (-sep, 0.0, bob_a)
        p2.location = (sep, 0.0, bob_b)
        p1.keyframe_insert(data_path="location", frame=f)
        p2.keyframe_insert(data_path="location", frame=f)

        r1.location = (-sep, 0.0, bob_a)
        r2.location = (sep, 0.0, bob_b)
        r1.rotation_euler = (t * 1.5, t * 1.0, 0.0)
        r2.rotation_euler = (-t * 1.5, t * 1.0, 0.0)
        r1.keyframe_insert(data_path="location", frame=f)
        r2.keyframe_insert(data_path="location", frame=f)
        r1.keyframe_insert(data_path="rotation_euler", frame=f)
        r2.keyframe_insert(data_path="rotation_euler", frame=f)

        if preset["beam"]:
            dx = 2.0 * sep
            dz = bob_b - bob_a
            length = math.hypot(dx, dz)
            tilt = math.atan2(dz, dx)
            beam.location = (0.0, 0.0, 0.5 * (bob_a + bob_b))
            beam.rotation_euler = (0.0, math.pi / 2 - tilt, 0.0)
            beam.scale = (1.0 + 0.35 * math.sin(t * 7.0), 1.0 + 0.35 * math.sin(t * 7.0), length)
            beam.keyframe_insert(data_path="location", frame=f)
            beam.keyframe_insert(data_path="rotation_euler", frame=f)
            beam.keyframe_insert(data_path="scale", frame=f)
            beam.hide_render = False
        else:
            beam.hide_render = True
            beam.keyframe_insert(data_path="hide_render", frame=f)

        # Camera per scene (with gentle drift)
        cam_obj.location = (
            preset["cam"][0] + 0.3 * math.sin(t * 0.3),
            preset["cam"][1] + 0.3 * math.cos(t * 0.25),
            preset["cam"][2] + 0.15 * math.sin(t * 0.4),
        )
        cam_obj.rotation_euler = (
            preset["rot"][0] + 0.03 * math.sin(t * 0.35),
            preset["rot"][1],
            preset["rot"][2] + 0.04 * math.sin(t * 0.3),
        )
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

        # Network nodes visibility + rotation
        show_nodes = preset["nodes"]
        for i, n in enumerate(nodes):
            n.hide_render = not show_nodes
            n.keyframe_insert(data_path="hide_render", frame=f)
            if show_nodes:
                ang = i * (2 * math.pi / 8) + t * 0.6
                n.location = (math.cos(ang) * 3.8, 1.2 + 0.4 * math.sin(t + i), math.sin(ang) * 3.8 + 0.5)
                n.keyframe_insert(data_path="location", frame=f)

        # World background color
        if bg:
            bg.inputs["Color"].default_value = (*preset["bg"], 1.0)
            bg.inputs["Strength"].default_value = 1.0

    # Frame change handler to update caption text per scene
    def update_caption(scn):
        f = scn.frame_current
        for start_f, end_f, idx, sc in frame_ranges:
            if start_f <= f <= end_f:
                caption_obj.data.body = wrap_caption(sc.get("caption", ""))
                title_obj.data.body = f"SCENE {idx + 1}  |  QUANTUM ENTANGLEMENT"
                break

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(update_caption)

    # Render settings
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    start_frame, end_frame = frame_range()
    scene.frame_start = max(1, start_frame or 1)
    scene.frame_end = min(end_frame or total_frames, total_frames)
    if scene.frame_end < scene.frame_start:
        print("No frames in this chunk; nothing to render.")
        return
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    scene.render.filepath = frame_pattern

    print(f"Rendering {total_frames} frames at {fps} fps to {frames_dir}...")
    bpy.ops.render.render(animation=True)
    print("Blender render complete.")


if __name__ == "__main__":
    main()
