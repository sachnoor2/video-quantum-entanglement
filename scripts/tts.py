"""Narrate every scene with Piper using the Pratham medium Hindi voice.

Piper renders each scene's Devanagari text into a 22050 Hz mono WAV locally,
pauses naturally between sentences, then a short warm chain gives it the low,
close "storyteller" tilt. Nothing here needs the network, so a run cannot fail
because a voice service dropped the connection.

Usage: python scripts/tts.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_RATE = 22050
PAUSE_SENTENCE = 0.42
PAUSE_BREAK = 0.78
PITCH_SEMITONES = -2.0


def require(path, hint):
    if not os.path.exists(path):
        sys.exit(f"{path} not found - {hint}")
    return path


def split_sentences(text):
    parts = [p.strip() for p in re.split(r"(?<=[\u0964.!?])\s+", text.strip())]
    parts = [p for p in parts if p]
    return parts or [text.strip()]


def synth(piper, voice, text, out_wav, length_scale):
    cmd = [
        piper,
        "--model", voice,
        "--output_file", out_wav,
        "--length_scale", str(length_scale),
    ]
    proc = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"piper failed: {proc.stderr.decode('utf-8', 'ignore')[:400]}")


def read_pcm(path):
    with wave.open(path, "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            sys.exit(f"{path}: expected mono 16-bit WAV from Piper")
        return w.getframerate(), w.readframes(w.getnframes())


def write_pcm(path, rate, frames):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)


def silence(rate, seconds):
    return b"\x00\x00" * int(rate * seconds)


def warm_chain(in_wav, out_wav):
    semis = 2 ** (PITCH_SEMITONES / 12.0)
    chain = ",".join([
        f"asetrate={SAMPLE_RATE * semis:.4f}",
        f"aresample={SAMPLE_RATE}",
        f"atempo={1 / semis:.4f}",
        "highpass=f=55",
        "equalizer=f=160:width_type=q:w=1.0:g=3",
        "equalizer=f=3300:width_type=q:w=1.4:g=-2.5",
        "treble=g=-3:f=6500:width_type=q:w=0.7",
        "acompressor=threshold=0.1:ratio=3:attack=10:release=200:makeup=1.5",
        "asoftclip=type=tanh:threshold=0.85",
        "aecho=0.9:0.85:41|73:0.13|0.08",
        "loudnorm=I=-18:TP=-1.5:LRA=11",
    ])
    proc = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", in_wav,
            "-af", chain,
            "-ar", str(SAMPLE_RATE), "-ac", "1",
            out_wav,
        ],
        capture_output=True,
    )
    if proc.returncode != 0:
        sys.exit(f"warm chain failed: {proc.stderr.decode('utf-8', 'ignore')[:400]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", default="narration.json")
    ap.add_argument("--out", default="public/audio")
    ap.add_argument("--piper", default=".piper/piper/piper")
    ap.add_argument("--voice", default=".piper/hi_IN-pratham-medium.onnx")
    ap.add_argument("--length-scale", type=float, default=None)
    args = ap.parse_args()

    require(args.piper, "download the Piper Linux build first")
    require(args.voice, "download the hi_IN-pratham-medium voice first")

    with open(args.script, encoding="utf-8") as f:
        raw = f.read()
    cfg, _ = json.JSONDecoder().raw_decode(raw.strip())
    length_scale = args.length_scale or float(cfg.get("lengthScale", 1.0))
    min_seconds = 60.0
    os.makedirs(args.out, exist_ok=True)

    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, scene in enumerate(cfg["scenes"]):
            sid = scene["id"]
            sentences = split_sentences(scene["text"])
            rate, pcm = None, b""
            for j, sentence in enumerate(sentences):
                chunk = os.path.join(tmp, f"{i:03d}-{j}.wav")
                synth(args.piper, args.voice, sentence, chunk, length_scale)
                r, data = read_pcm(chunk)
                if rate is None:
                    rate = r
                elif r != rate:
                    sys.exit(f"{sid}: mixed sample rates ({rate} vs {r})")
                pcm += data
                pause = PAUSE_BREAK if j < len(sentences) - 1 else PAUSE_SENTENCE
                pcm += silence(rate, pause)
            if min_seconds > 0:
                audio_seconds = len(pcm) / (rate * 2)
                if audio_seconds < min_seconds:
                    pcm += silence(rate, min_seconds - audio_seconds)
            raw = os.path.join(tmp, f"{i:03d}-raw.wav")
            write_pcm(raw, rate, pcm)
            final = os.path.join(args.out, f"{sid}.wav")
            warm_chain(raw, final)
            print(f"{sid:24s} {len(sentences)} sentence(s) -> {final}")
            total += 1

    print(f"narrated {total} scenes with {os.path.basename(args.voice)}")


if __name__ == "__main__":
    main()
