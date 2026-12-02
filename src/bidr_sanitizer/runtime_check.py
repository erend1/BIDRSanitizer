"""Offline inference and synthetic export diagnostics."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from bidr_sanitizer.inference_device import resolve_torch_device


def _report_runtime_devices(paddle_device: str, device: str | None) -> None:
    import torch

    torch_device = resolve_torch_device(torch, device)
    probe = torch.ones(1, device=torch_device) + 1
    if float(probe.item()) != 2.0:
        raise RuntimeError("PyTorch device calculation returned a bad result.")

    print(f"PaddleOCR device: {paddle_device}")
    print(f"PyTorch device: {torch_device}")
    if torch_device.startswith("cuda"):
        print(f"PyTorch GPU: {torch.cuda.get_device_name(torch_device)}")


def check_inference_runtime(
    *,
    device: str | None = None,
    image: Path | None = None,
) -> None:
    from bidr_sanitizer.ocr.paddle_adapter import PaddleOCRAdapter

    with PaddleOCRAdapter(device=device) as ocr:
        _report_runtime_devices(ocr.device, device)
        if image is not None:
            print(f"OCR smoke detections: {len(ocr.recognize(image))}")


def check_synthetic_export(*, device: str | None = None) -> bool:
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    from bidr_sanitizer.engine import OfflineImageSanitizer

    with TemporaryDirectory(prefix="bidr-doctor-") as directory:
        source = Path(directory) / "synthetic.png"
        output = Path(directory) / "redacted.png"

        ink = Image.new("1", (600, 180))
        ImageDraw.Draw(ink).text(
            (40, 65),
            "demo@example.invalid",
            fill=1,
            font=ImageFont.load_default(size=32),
        )
        image = Image.new("RGB", ink.size, "white")
        image.paste((28, 63, 135), mask=ink)
        image.save(source)

        with OfflineImageSanitizer(device=device) as sanitizer:
            _report_runtime_devices(sanitizer.ocr_device, device)
            result = sanitizer.sanitize(source, output)

        with Image.open(output) as redacted:
            if redacted.size != ink.size:
                return False
            covered = ImageChops.multiply(ink.convert("RGB"), redacted.convert("RGB"))
            return result.passed and covered.getbbox() is None
