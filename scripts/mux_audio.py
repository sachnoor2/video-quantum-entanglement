"""Join the Blender frames and the per-scene narration into one MP4.

The manifest lists the scenes in narration order, so concatenating their WAVs in
that order gives an audio track that lines up with the rendered frames.

Usage: python scripts/mux_audio.py
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "public", "audio")
VIDEO_DIR = os.path.join(ROOT, "public", "video")


def main():
    manifest_path = os.path.join(ROOT, "src", "manifest.json")
    if not os.path.exists(manifest_path):
        sys.exit(f"missing manifest: {manifest_path}")
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    fps = int(manifest.get("fps", 30))
    wavs = [os.path.join(AUDIO_DIR, f"{scene['id']}.wav") for scene in manifest["scenes"]]
    missing = [w for w in wavs if not os.path.exists(w)]
    if missing:
        sys.exit(f"missing audio: {missing}")

    concat = os.path.join(AUDIO_DIR, "concat.txt")
    with open(concat, "w", encoding="utf-8") as f:
        for wav in wavs:
            f.write(f"file '{wav}'\n")

    narration = os.path.join(AUDIO_DIR, "narration.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", concat, "-c", "copy", narration],
        check=True,
    )

    frames = os.path.join(VIDEO_DIR, "frames", "frame_%04d.jpg")
    if not os.path.exists(os.path.join(VIDEO_DIR, "frames", "frame_0001.jpg")):
        sys.exit("no rendered frames: public/video/frames/frame_0001.jpg is missing")

    out = os.path.join(VIDEO_DIR, "quantum-entanglement.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-framerate", str(fps), "-i", frames,
         "-i", narration,
         "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", out],
        check=True,
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
