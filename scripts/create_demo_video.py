"""Generate a synthetic, privacy-safe MP4 for fleet smoke tests (no API calls)."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, FPS, SECONDS = 640, 360, 15, 6


def frame(index: int) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#b7d4dd")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 145, WIDTH, HEIGHT), fill="#8ca287")
    draw.polygon([(265, 145), (375, 145), (590, HEIGHT), (50, HEIGHT)], fill="#444d50")
    for n in range(6):
        y = 145 + ((index * 3 + n * 42) % 215)
        half_width = max(1, (y - 140) // 35)
        draw.rectangle((320 - half_width, y, 320 + half_width, min(y + 15, HEIGHT)), fill="#f4e0a4")
    # Deliberately schematic obstacles, not photos or ground truth for vision evaluation.
    y = 175 + (index * 2) % 160
    draw.ellipse((230, y, 290, y + 16), fill="#242a2c")
    draw.rectangle((490, 255, 515, 277), fill="#a87b4d")
    draw.rectangle((515, 242, 539, 277), fill="#c5a475")
    draw.rectangle((0, 0, WIDTH, 45), fill="#103b40")
    label = Image.new("RGB", (310, 19), "#103b40")
    ImageDraw.Draw(label).text((4, 3), "SIMULACAO SINTETICA - NAO E VIDEO REAL", font=ImageFont.load_default(), fill="white")
    image.paste(label.resize((620, 38), Image.Resampling.NEAREST), (10, 3))
    return image


def create(output: Path) -> None:
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"Arquivo ja existe: {output}. Escolha outro --output.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        temp = Path(folder)
        for index in range(FPS * SECONDS):
            frame(index).save(temp / f"frame-{index:04d}.png")
        staged = temp / "fixture.mp4"
        subprocess.run([
            imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
            "-framerate", str(FPS), "-i", str(temp / "frame-%04d.png"),
            "-an", "-map_metadata", "-1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(staged),
        ], check=True, timeout=90)
        # Exclusive creation protects an existing fixture, including concurrent runs.
        with output.open("xb") as destination:
            destination.write(staged.read_bytes())
    print(f"Video sintetico criado: {output} ({SECONDS} s, {FPS} fps, sem audio)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "backups" / "browser-fixture.mp4")
    args = parser.parse_args()
    create(args.output)
