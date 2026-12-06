import pathlib

script = pathlib.Path("scripts/render_blender.py")
src = script.read_text()

# 1. Base fix: remove the fixed 3D rotation from text objects.
if "attach_overlay_text" not in src:
    old_text = '''    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.rotation_euler = (math.pi / 2, 0, 0)
'''
    new_text = '''    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
'''
    if old_text in src:
        src = src.replace(old_text, new_text, 1)

    anchor = 'def wrap_caption(text, max_chars=46):'
    helper = '''def attach_overlay_text(obj, camera, local_location):
    """Parent text to the camera so it stays flat and fully on screen."""
    obj.parent = camera
    obj.location = local_location
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)


'''
    if anchor in src:
        src = src.replace(anchor, helper + anchor, 1)

old_caption = '''    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 3.0), 0.38, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, -1.6), 0.26, mat_text)'''
new_caption = '''    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 0.0), 0.014, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, 0.0), 0.0115, mat_text)'''
if old_caption in src:
    src = src.replace(old_caption, new_caption, 1)

# 2. Move overlays very close to the lens and size the title down so nothing clips or occludes.
old_attach = '''    attach_overlay_text(title_obj, cam_obj, (0.0, 0.85, -5.0))
    attach_overlay_text(caption_obj, cam_obj, (0.0, -0.62, -5.0))'''
new_attach = '''    attach_overlay_text(title_obj, cam_obj, (0.0, 0.090, -0.5))
    attach_overlay_text(caption_obj, cam_obj, (0.0, -0.062, -0.5))'''
if old_attach in src:
    src = src.replace(old_attach, new_attach, 1)

# 3. Keep the previously applied sizes in sync with the closer overlay plane.
old_sizes = '''    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 0.0), 0.19, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, 0.0), 0.115, mat_text)'''
new_sizes = '''    title_obj = create_text("Title", "QUANTUM ENTANGLEMENT", (0.0, 0.0, 0.0), 0.014, mat_title)
    caption_obj = create_text("Caption", "", (0.0, 0.0, 0.0), 0.0115, mat_text)'''
if old_sizes in src:
    src = src.replace(old_sizes, new_sizes, 1)

script.write_text(src)
print("render script updated")
