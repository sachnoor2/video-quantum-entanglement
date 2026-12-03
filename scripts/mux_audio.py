import json
import os
import shutil
import subprocess
import tempfile


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    manifest_path = os.path.join(repo_root, "src", "manifest.json")
    frames_dir = os.path.join(repo_root, "public", "video", "frames")
    final_mp4 = os.path.join(repo_root, "public", "video", "quantum-entanglement.mp4")

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    fps = int(manifest.get("fps", 30))
    scenes = manifest.get("scenes", [])

    with tempfile.TemporaryDirectory() as tmpdir:
        padded_wavs = []
        for sc in scenes:
            sc_id = sc["id"]
            target_dur = sc["frames"] / fps
            in_wav = os.path.join(repo_root, "public", "audio", f"{sc_id}.wav")
            out_wav = os.path.join(tmpdir, f"{sc_id}.wav")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    in_wav,
                    "-af",
                    f"apad=whole_dur={target_dur:.6f}",
                    "-t",
                    f"{target_dur:.6f}",
                    "-ar",
                    "44100",
                    "-ac",
                    "1",
                    out_wav,
                ],
                check=True,
            )
            padded_wavs.append(out_wav)

        concat_list = os.path.join(tmpdir, "concat.txt")
        with open(concat_list, "w", encoding="utf-8") as f:
            for w in padded_wavs:
                safe_path = w.replace("\\", "/").replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")

        full_wav = os.path.join(tmpdir, "full_narration.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", full_wav],
            check=True,
        )

        frame_input = os.path.join(frames_dir, "frame_%04d.jpg")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                frame_input,
                "-i",
                full_wav,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "20",
                "-preset",
                "fast",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-shortest",
                final_mp4,
            ],
            check=True,
        )

    if os.path.exists(frames_dir):
        shutil.rmtree(frames_dir)
    print(f"Created final video: {final_mp4}")


if __name__ == "__main__":
    main()
