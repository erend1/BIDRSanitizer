from pathlib import Path
import subprocess
import sys
import venv

import pytest

from bidr_sanitizer.models import BoundingBox
from bidr_sanitizer.ocr import paddle_adapter
from bidr_sanitizer.ocr.linux_worker import configured_worker_python


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux OCR worker")


@pytest.fixture
def worker_python(tmp_path):
    worker_venv = tmp_path / "worker"
    venv.create(worker_venv, with_pip=False, symlinks=True)
    return worker_venv / "bin" / "python"


def test_linux_worker_uses_a_separate_interpreter(monkeypatch, worker_python, tmp_path, capfd):
    site = subprocess.check_output(
        [str(worker_python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
        text=True,
    )
    site_packages = Path(site.strip())
    source_dir = Path(__file__).resolve().parents[1] / "src"
    (site_packages / "bidr-test-src.pth").write_text(f"{source_dir}\n", encoding="utf-8")
    (site_packages / "paddle.py").write_text(
        "from types import SimpleNamespace\n"
        "device = SimpleNamespace(is_compiled_with_cuda=lambda: True, "
        "cuda=SimpleNamespace(device_count=lambda: 1))\n",
        encoding="utf-8",
    )
    (site_packages / "paddleocr.py").write_text(
        "import sys\n"
        "from types import SimpleNamespace\n"
        "class PaddleOCR:\n"
        "    def __init__(self, *, device, **kwargs):\n"
        "        assert device == 'gpu:0'\n"
        "        assert 'modelscope' in sys.modules and 'torch' not in sys.modules\n"
        "    def predict(self, path, **kwargs):\n"
        "        print(path, flush=True)\n"
        "        return [SimpleNamespace(json={'rec_texts': ['synthetic'], "
        "'rec_scores': [0.95], 'rec_boxes': [[1, 2, 3, 4]]})]\n",
        encoding="utf-8",
    )
    parent_packages = tmp_path / "parent-packages"
    parent_packages.mkdir()
    (parent_packages / "paddle.py").write_text("raise RuntimeError('wrong environment')\n", encoding="utf-8")
    image = tmp_path / "synthetic.png"
    image.touch()

    monkeypatch.setenv("PYTHONPATH", str(parent_packages))
    monkeypatch.setenv("BIDR_PADDLE_PYTHON", str(worker_python))
    monkeypatch.setattr(paddle_adapter, "require_local_model", lambda *args, **kwargs: None)

    assert configured_worker_python() == worker_python
    with paddle_adapter.PaddleOCRAdapter(device="gpu:0") as adapter:
        worker = adapter._worker
        assert adapter.device == "gpu:0"
        (item,) = adapter.recognize(image)
        assert item.text == "synthetic"
        assert item.bbox == BoundingBox(1, 2, 3, 4)

    assert not worker.is_alive()
    assert str(image) not in capfd.readouterr().out


def test_linux_worker_reports_a_missing_worker_install(monkeypatch, worker_python):
    monkeypatch.setenv("BIDR_PADDLE_PYTHON", str(worker_python))
    monkeypatch.setattr(paddle_adapter, "require_local_model", lambda *args, **kwargs: None)

    with pytest.raises(RuntimeError, match="Check the BIDR installation in BIDR_PADDLE_PYTHON"):
        paddle_adapter.PaddleOCRAdapter(device="cpu")


def test_linux_worker_rejects_a_relative_interpreter(monkeypatch):
    monkeypatch.setenv("BIDR_PADDLE_PYTHON", "python")
    with pytest.raises(ValueError, match="absolute path to an executable Python"):
        configured_worker_python()
