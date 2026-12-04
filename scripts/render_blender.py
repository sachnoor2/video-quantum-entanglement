import json
import math
import os
import sys
import bpy

def frame_range():
    """Optional CLI range so the workflow can split the render across jobs."""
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
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    return obj


def create_beam(name, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.05, depth=1.0, location=(0, 0, 0), rotation=(0, math.pi / 2, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(material)
    return obj


def create_ring(name, location, radius, material):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius,
        minor_radius=0.03,
        major_segments=36,
        minor_segments=12,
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
    obj.rotation_euler = (math.pi / 2, 0, 0)
    obj.data.materials.append(material)
    return obj


def wrap_caption(text, max_chars=42):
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
    return "\n".join(lines[:3])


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

    # World background: deep space dark blue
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
    cam_obj.location = (0.0, -9.5, 0.4)
    cam_obj.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.camera = cam_obj

    # Materials
    mat_cyan = make_emission_material("CyanParticle", (0.1, 0.85, 1.0), strength=5.0)
    mat_magenta = make_emission_material("MagentaParticle", (1.0, 0.2, 0.75), strength=5.0)
    mat_beam = make_emission_material("EntangleBeam", (0.55, 0.45, 1.0), strength=3.0)
    mat_ring = make_emission_material("OrbitRing", (0.2, 0.6, 0.9), strength=2.2)
    mat_star = make_emission_material("StarMat", (0.7, 0.8, 1.0), strength=1.5)
    mat_text = make_emission_material("CaptionText", (0.95, 0.97, 1.0), strength=2.5)
    mat_title = make_emission_material("TitleText", (0.4, 0.9, 1.0), strength=3.0)

    # Background stars
    for i in range(28):
        angle = i * 2.39996
        dist = 3.5 + (i % 7) * 0.9
        x = math.cos(angle) * dist * 1.4
        z = math.sin(angle) * dist * 0.8 + 0.4
        y = 3.5 + (i % 5) * 1.2
        create_sphere(f"Star_{i}", (x, y, z), 0.035 + (i % 3) * 0.015, mat_star)

    # Two entangled particles + rings + connecting beam
    p1 = create_sphere("Particle_A", (-2.2, 0.0, 0.8), 0.55, mat_cyan)
    p2 = create_sphere("Particle_B", (2.2, 0.0, 0.8), 0.55, mat_magenta)
    r1 = create_ring("Ring_A", (-2.2, 0.0, 0.8), 0.95, mat_ring)
    r2 = create_ring("Ring_B", (2.2, 0.0, 0.8), 0.95, mat_ring)
    beam = create_beam("EntangleBeam", mat_beam)

    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 2.55), 0.34, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, -1.35), 0.24, mat_text)

    # Build frame -> scene mapping
    frame_ranges = []
    cur_frame = 1
    for idx, sc in enumerate(scenes):
        sc_frames = int(sc["frames"])
        start_f = cur_frame
        end_f = cur_frame + sc_frames - 1
        frame_ranges.append((start_f, end_f, idx, sc))
        cur_frame += sc_frames

    # Keyframe animation every 6 frames for smooth motion and fast setup
    for f in range(1, total_frames + 1, 6):
        t = (f - 1) / fps
        sep = 2.0 + 0.65 * math.sin(t * 0.45)
        bob_a = 0.8 + 0.25 * math.sin(t * 1.8)
        bob_b = 0.8 - 0.25 * math.sin(t * 1.8)

        p1.location = (-sep, 0.0, bob_a)
        p2.location = (sep, 0.0, bob_b)
        p1.keyframe_insert(data_path="location", frame=f)
        p2.keyframe_insert(data_path="location", frame=f)

        r1.location = (-sep, 0.0, bob_a)
        r2.location = (sep, 0.0, bob_b)
        r1.rotation_euler = (t * 1.4, t * 0.9, 0.0)
        r2.rotation_euler = (-t * 1.4, t * 0.9, 0.0)
        r1.keyframe_insert(data_path="location", frame=f)
        r2.keyframe_insert(data_path="location", frame=f)
        r1.keyframe_insert(data_path="rotation_euler", frame=f)
        r2.keyframe_insert(data_path="rotation_euler", frame=f)

        dx = 2.0 * sep
        dz = bob_b - bob_a
        length = math.hypot(dx, dz)
        tilt = math.atan2(dz, dx)
        beam.location = (0.0, 0.0, 0.5 * (bob_a + bob_b))
        beam.rotation_euler = (0.0, math.pi / 2 - tilt, 0.0)
        beam.scale = (1.0 + 0.4 * math.sin(t * 6.0), 1.0 + 0.4 * math.sin(t * 6.0), length)
        beam.keyframe_insert(data_path="location", frame=f)
        beam.keyframe_insert(data_path="rotation_euler", frame=f)
        beam.keyframe_insert(data_path="scale", frame=f)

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

    # Render settings: Cycles CPU (headless-safe on Windows Server without GPU)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 2
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 1
    scene.cycles.volume_bounces = 0

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    start_frame, end_frame = frame_range()
    scene.frame_start = max(1, start_frame or 1)
    scene.frame_end = min(end_frame or total_frames, total_frames)
    if scene.frame_end < scene.frame_start:
        print("No frames in this chunk; nothing to render.")
        return

    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = frame_pattern

    print(f"Rendering {total_frames} frames at {fps} fps to {frames_dir}...")
    bpy.ops.render.render(animation=True)
    print("Blender render complete.")


if __name__ == "__main__":
    main()
