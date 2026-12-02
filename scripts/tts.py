"""Generate one processed WAV per narration scene using edge_tts.

Voice: edge_tts hi-IN-MadhurNeural (male Hindi, Hinglish supported)

Usage: python scripts/tts.py
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "public", "audio")
VOICE = "hi-IN-MadhurNeural"


def synth(text: str, out_mp3: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, VOICE, rate="-4%", pitch="-2Hz")
    asyncio.run(communicate.save(out_mp3))


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout + p.stderr)
        raise SystemExit(f"command failed: {cmd[0]}")


def main():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    with open(os.path.join(ROOT, "narration.json"), encoding="utf-8") as f:
        narration = json.load(f)

    for scene in narration["scenes"]:
        sid = scene["id"]
        final = os.path.join(AUDIO_DIR, f"{sid}.wav")
        with tempfile.TemporaryDirectory() as td:
            raw = os.path.join(td, "raw.mp3")
            synth(scene["text"], raw)
            run([
                "ffmpeg", "-y", "-v", "error", "-i", raw,
                "-af", (
                    "highpass=f=55,"
                    "equalizer=f=160:w=1.0:g=3,"
                    "equalizer=f=3300:w=1.4:g=-2.5,"
                    "treble=g=-3:f=6500,"
                    "acompressor=threshold=0.1:ratio=3:attack=10:release=200:makeup=1.5,"
                    "asoftclip=type=tanh:threshold=0.85,"
                    "aecho=0.9:0.85:41|73:0.13|0.08,"
                    "loudnorm=I=-18:TP=-1.5:LRA=11"
                ),
                "-ar", "48000", "-ac", "1", final,
            ])
        print("wrote", final)


if __name__ == "__main__":
    main()