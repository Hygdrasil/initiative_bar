#!/usr/bin/env python3
"""Show pnp_map's initiative image on a Thermalright LCD."""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

import websockets
from PIL import Image, ImageColor, ImageDraw, ImageFont


DEFAULT_WS_URL = "ws://127.0.0.1:8001/api/ws"
DEFAULT_IMAGE_URL = "http://127.0.0.1:8001/api/initiative/image"
STARTUP_TEXT = "medival token game"
STARTUP_SIZE = (640, 480)
MAX_IMAGE_BYTES = 20 * 1024 * 1024
RECONNECT_DELAYS = (1, 2, 5, 10, 30)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display pnp_map initiative updates on a TRCC LCD."
    )
    parser.add_argument(
        "device_key",
        nargs="?",
        default=None,
        help="TRCC LCD device key, for example 0402:3922 (from `trcc detect`).",
    )
    parser.add_argument("--ws-url", default=DEFAULT_WS_URL,
                        help=f"pnp_map WebSocket (default: {DEFAULT_WS_URL})")
    parser.add_argument("--image-url", default=DEFAULT_IMAGE_URL,
                        help=f"pnp_map image endpoint (default: {DEFAULT_IMAGE_URL})")
    parser.add_argument("--trcc", default="trcc",
                        help="TRCC executable name or path (default: trcc)")
    parser.add_argument(
        "--background", default="#f5f5be",
        help="Startup background color as a hex value (default: #f5f5be).",
    )
    return parser.parse_args()


def _create_startup_image(path: Path, background: str) -> None:
    color = ImageColor.getrgb(background)
    canvas = Image.new("RGB", STARTUP_SIZE, color)
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=44)
    bounds = draw.textbbox((0, 0), STARTUP_TEXT, font=font)
    text_width = bounds[2] - bounds[0]
    text_height = bounds[3] - bounds[1]
    x = (STARTUP_SIZE[0] - text_width) // 2 - bounds[0]
    y = (STARTUP_SIZE[1] - text_height) // 2 - bounds[1]
    draw.text((x, y), STARTUP_TEXT, fill="#29251f", font=font)
    canvas.save(path, format="PNG")


def _send_image(trcc_command: str, device_key: str, image_path: Path) -> None:
    command = [trcc_command, "display", "send-image", device_key, str(image_path)]
    result = subprocess.run(command, check=False)
    if result.returncode:
        raise RuntimeError(
            f"TRCC could not display {image_path.name} on {device_key} "
            f"(exit status {result.returncode})."
        )


def _detect_device_key(trcc_command: str) -> str:
    result = subprocess.run(
        [trcc_command, "status", "--json"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(
            "Could not detect a TRCC LCD device with `trcc status --json`. "
            f"{detail}"
        )
    try:
        status = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("TRCC returned invalid device status JSON.") from error

    keys = [
        device.get("key")
        for device in status.get("lcd_devices", [])
        if isinstance(device, dict) and isinstance(device.get("key"), str)
    ]
    if not keys:
        raise RuntimeError(
            "TRCC found no connected LCD. Run `trcc detect`, then "
            "`trcc device connect <key>`."
        )
    if len(keys) > 1:
        raise RuntimeError(
            "TRCC found multiple LCDs: " + ", ".join(keys) + ". "
            "Pass the desired device key as an argument."
        )
    print(f"Automatically selected TRCC LCD {keys[0]}.", flush=True)
    return keys[0]


def _image_extension(content_type: str, data: bytes) -> str:
    extensions = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/bmp": ".bmp",
        "image/x-ms-bmp": ".bmp",
        "image/webp": ".webp",
    }
    extension = extensions.get(content_type.lower())
    if extension:
        return extension

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"BM"):
        return ".bmp"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    raise ValueError(f"pnp_map returned an unsupported image type: {content_type}")


def _fetch_image(url: str) -> tuple[bytes, str]:
    request = Request(url, headers={"Accept": "image/png,image/jpeg,image/webp,image/bmp"})
    with urlopen(request, timeout=15) as response:
        data = response.read(MAX_IMAGE_BYTES + 1)
        content_type = response.headers.get_content_type()
    if not data:
        raise ValueError("pnp_map returned an empty initiative image.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"initiative image exceeds {MAX_IMAGE_BYTES} bytes.")
    return data, _image_extension(content_type, data)


async def _listen(args: argparse.Namespace, temp_dir: Path) -> None:
    attempt = 0
    while True:
        try:
            async with websockets.connect(
                args.ws_url,
                open_timeout=10,
                close_timeout=5,
                ping_interval=20,
            ) as socket:
                print(f"Connected to pnp_map at {args.ws_url}.", flush=True)
                attempt = 0
                async for raw_message in socket:
                    if not isinstance(raw_message, str):
                        continue
                    try:
                        update = json.loads(raw_message)
                    except json.JSONDecodeError:
                        print("Ignored an invalid JSON WebSocket message.", file=sys.stderr)
                        continue

                    if not isinstance(update, dict) or "Initiative" not in update:
                        continue

                    try:
                        data, extension = await asyncio.to_thread(
                            _fetch_image, args.image_url
                        )
                        image_path = temp_dir / f"initiative{extension}"
                        image_path.write_bytes(data)
                        await asyncio.to_thread(
                            _send_image, args.trcc, args.device_key, image_path
                        )
                        print("Initiative image updated on the LCD.", flush=True)
                    except Exception as error:
                        print(f"Could not update the initiative image: {error}",
                              file=sys.stderr, flush=True)
            print("pnp_map closed the WebSocket; reconnecting in 1s.",
                  file=sys.stderr, flush=True)
            await asyncio.sleep(RECONNECT_DELAYS[0])
        except asyncio.CancelledError:
            raise
        except Exception as error:
            delay = RECONNECT_DELAYS[min(attempt, len(RECONNECT_DELAYS) - 1)]
            print(
                f"pnp_map connection failed ({error}); retrying in {delay}s.",
                file=sys.stderr,
                flush=True,
            )
            attempt += 1
            await asyncio.sleep(delay)


async def _run(args: argparse.Namespace) -> None:
    # Validate the user-supplied color before touching the device.
    ImageColor.getrgb(args.background)
    if args.device_key is None:
        args.device_key = await asyncio.to_thread(_detect_device_key, args.trcc)
    with tempfile.TemporaryDirectory(prefix="initiative-display-") as temporary:
        temp_dir = Path(temporary)
        startup_path = temp_dir / "startup.png"
        _create_startup_image(startup_path, args.background)
        await asyncio.to_thread(
            _send_image, args.trcc, args.device_key, startup_path
        )
        print("Startup screen displayed; waiting for initiative updates.", flush=True)
        await _listen(args, temp_dir)


def main() -> int:
    args = _arguments()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        print("Initiative display stopped.")
    except Exception as error:
        print(f"Initiative display failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
