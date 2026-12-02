from types import SimpleNamespace

from PIL import Image
import pytest

from bidr_sanitizer import engine, runtime_check


@pytest.mark.parametrize("cover_ink", [True, False])
def test_synthetic_export_checks_pixels_independently(monkeypatch, cover_ink):
    temporary_files = []

    class FakeSanitizer:
        ocr_device = "cpu"

        def __init__(self, *, device):
            assert device == "cpu"

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def sanitize(self, source, output):
            temporary_files.extend((source, output))
            with Image.open(source) as image:
                if cover_ink:
                    Image.new("RGB", image.size, "black").save(output)
                else:
                    image.save(output)
            return SimpleNamespace(passed=True)

    monkeypatch.setattr(engine, "OfflineImageSanitizer", FakeSanitizer)
    monkeypatch.setattr(runtime_check, "_report_runtime_devices", lambda *_: None)

    assert runtime_check.check_synthetic_export(device="cpu") is cover_ink
    assert all(not path.exists() for path in temporary_files)
