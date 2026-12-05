#!/usr/bin/env python3
"""Render a 30-second vertical ReBuzz promo screenshot.

Requirements:
- Python 3.10+
- Pillow
- NumPy
- FFmpeg on PATH

Install:
  py -m pip install Pillow numpy
  winget install Gyan.FFmpeg
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1920
FPS = 30
CYAN = (53, 213, 232)
WHITE = (244, 247, 250)
MUTED = (190, 202, 211)

SCENES = [
    (0, 3.5, "ReBuzz", "MODULAR MUSIC CREATION"),
    (3.5, 7, "Free to create.", "A FREE DIGITAL AUDIO WORKSTATION"),
    (7, 11, "Make ideas happen faster.", "AN INCREDIBLY FAST WORKFLOW"),
    (11, 15, "Make it your own.", "UNIQUE FLEXIBILITY"),
    (15, 19, "MIDI 2.0", "MODERN MIDI SUPPORT"),
    (19, 23, "Your plugins. Your sound.", "32- AND 64-BIT VST2 / VST3 SUPPORT"),
    (23, 26.5, "Record every channel.", "MULTI-CHANNEL RECORDING"),
    (26.5, 30, "Try ReBuzz for free.", "INDIVIDUALITY INCLUDED • DOWNLOAD NOW"),
]


def load_font(size: int, bold: bool = False):
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"]
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def fit_cover(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    return ImageOps.fit(
        image.convert("RGB"),
        size,
        method=Image.Resampling.LANCZOS,
    )


def choose_image(path: str | None) -> Path:
    if path:
        image_path = Path(path).expanduser()
        if not image_path.is_file():
            raise FileNotFoundError(f"Screenshot not found: {image_path}")
        return image_path

    for candidate in (
        Path("images/ReBuzzMachineView.png"),
        Path("images/ReBuzzEditorView.png"),
    ):
        if candidate.is_file():
            return candidate

    raise FileNotFoundError(
        "No screenshot found. Pass --image PATH."
    )


def fade_alpha(t: float, start: float, end: float) -> float:
    fade = min(0.35, (end - start) / 3)
    return max(
        0.0,
        min(1.0, (t - start) / fade, (end - t) / fade),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", help="ReBuzz screenshot or UI image")
    parser.add_argument("--audio", help="Optional licensed music file")
    parser.add_argument(
        "--output",
        default="rebuzz-promo.mp4",
        help="Output MP4 path",
    )
    parser.add_argument("--duration", type=float, default=30.0)
    parser.add_argument("--fps", type=int, default=FPS)
    args = parser.parse_args()

    if args.duration <= 0 or args.fps <= 0:
        parser.error("--duration and --fps must be positive")

    if not shutil.which("ffmpeg"):
        parser.error("FFmpeg was not found on PATH.")

    audio_path = Path(args.audio).expanduser() if args.audio else None
    if audio_path and not audio_path.is_file():
        parser.error(f"Audio file not found: {audio_path}")

    source_path = choose_image(args.image)
    source = Image.open(source_path).convert("RGB")

    background = fit_cover(source, (W, H)).filter(
        ImageFilter.GaussianBlur(34)
    )
    background = Image.blend(
        background,
        Image.new("RGB", (W, H), (20, 24, 30)),
        0.62,
    )

    panel_w, panel_h = 1000, 572
    panel = fit_cover(source, (panel_w, panel_h))

    title_font = load_font(76, True)
    kicker_font = load_font(28, True)
    small_font = load_font(24)

    duration = args.duration
    fps = args.fps
    frame_count = math.ceil(duration * fps)
    out = Path(args.output).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)

    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(fps),
        "-i",
        "-",
    ]

    if audio_path:
        command += [
            "-stream_loop",
            "-1",
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
        ]
    else:
        command += ["-an"]

    command += [
        "-t",
        str(duration),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
    ]

    if audio_path:
        command += [
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-af",
            "afade=t=out:st="
            + str(max(0, duration - 1.2))
            + ":d=1.2",
        ]

    command += [
        "-movflags",
        "+faststart",
        str(out),
    ]

    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert process.stdin is not None

    for i in range(frame_count):
        t = i / fps
        frame = background.copy()
        draw = ImageDraw.Draw(frame, "RGBA")

        draw.rectangle((0, 0, W, 18), fill=(*CYAN, 210))

        draw.rounded_rectangle(
            (38, 430, W - 38, 1104),
            radius=32,
            fill=(10, 14, 19, 115),
            outline=(*CYAN, 130),
            width=2,
        )

        scale = 1.0 + 0.035 * (t / duration)
        scaled_w = int(panel_w * scale)
        scaled_h = int(panel_h * scale)

        shot = panel.resize(
            (scaled_w, scaled_h),
            Image.Resampling.LANCZOS,
        )

        crop_x = (scaled_w - panel_w) // 2
        crop_y = (scaled_h - panel_h) // 2
        shot = shot.crop(
            (
                crop_x,
                crop_y,
                crop_x + panel_w,
                crop_y + panel_h,
            )
        )

        frame.paste(shot, ((W - panel_w) // 2, 481))

        draw = ImageDraw.Draw(frame, "RGBA")
        draw.rounded_rectangle(
            (40, 481, W - 40, 1053),
            radius=16,
            outline=(255, 255, 255, 190),
            width=2,
        )

        scene = next(
            (scene for scene in SCENES if scene[0] <= t < scene[1]),
            SCENES[-1],
        )

        start, end, headline, kicker = scene
        alpha = int(255 * fade_alpha(t, start, end))

        headline_box = draw.textbbox(
            (0, 0),
            headline,
            font=title_font,
        )

        headline_width = headline_box[2] - headline_box[0]
        fit_scale = min(1.0, 980 / max(1, headline_width))

        active_title = (
            title_font
            if fit_scale == 1
            else load*

