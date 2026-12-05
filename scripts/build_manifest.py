"""Measure every WAV and write src/manifest.json. Never type a duration."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def probe_seconds(path: str) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", path,
    ], text=True).strip()
    return float(out)


def main():
    with open(os.path.join(ROOT, "narration.json"), encoding="utf-8") as f:
        raw = f.read()
    narration, _ = json.JSONDecoder().raw_decode(raw.strip())

    fps = int(narration["fps"])
    pad = float(narration.get("pad", 0))
    min_seconds = float(narration.get("minSeconds", 0))
    scale = float(narration.get("lengthScale", 1.0))

    scenes = []
    total = 0
    for scene in narration["scenes"]:
        wav = os.path.join(ROOT, "public", "audio", f"{scene['id']}.wav")
        if not os.path.exists(wav):
            sys.exit(f"missing audio: {wav}")
        seconds = max(probe_seconds(wav) * scale, min_seconds)
        frames = int(round((seconds + pad) * fps))
        scenes.append({
            "id": scene["id"],
            "seconds": round(seconds, 3),
            "frames": frames,
            "caption": scene["caption"],
        })
        total += frames
        print(f"{scene['id']:<14} {seconds:6.2f}s  {frames:5d} frames")

    manifest = {
        "fps": fps,
        "pad": pad,
        "engine": "piper",
        "voice": narration.get("voice", ""),
        "totalFrames": total,
        "scenes": scenes,
    }
    out = os.path.join(ROOT, "src", "manifest.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"total {total} frames = {total / fps:.2f}s at {fps}fps -> {out}")


if __name__ == "__main__":
    main()
