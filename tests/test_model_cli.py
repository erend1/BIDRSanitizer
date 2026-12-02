from __future__ import annotations

from types import SimpleNamespace

import pytest

from bidr_sanitizer import model_cli, runtime_check


def test_model_help_does_not_require_downloader(
    capsys,
):
    with pytest.raises(SystemExit) as exc_info:
        model_cli.main(["--help"])

    assert exc_info.value.code == 0
    output = capsys.readouterr()
    assert "bidr-models" in output.out
    assert "install" in output.out
    assert "check" in output.out


def test_model_check_reports_all_missing_models(
    tmp_path,
    capsys,
):
    result = model_cli.main(
        [
            "check",
            "--models-dir",
            str(tmp_path / "models"),
            "--quick",
        ]
    )

    assert result == 1
    output = capsys.readouterr()
    assert "MODEL CHECK FAILED" in output.out
    assert "PP-OCRv5_server_det" in output.out
    assert "gliner_multi_pii-v1" in output.out
    assert "face_detection_yunet_2023mar.onnx" in output.out
    assert "yolos-small-signature-detection" in output.out


def test_doctor_checks_model_files_before_loading_inference(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("BIDR_MODELS_DIR", str(tmp_path))

    def unexpected_runtime(**kwargs):
        pytest.fail("Inference must not start without the required models")

    monkeypatch.setattr(runtime_check, "check_inference_runtime", unexpected_runtime)

    assert model_cli.main(["doctor"]) == 1
    assert "bidr-models install" in capsys.readouterr().err


def test_doctor_smoke_uses_requested_device(monkeypatch, capsys):
    monkeypatch.setattr(model_cli, "_run_check", lambda *args, **kwargs: 0)

    def check_export(*, device):
        assert device == "cpu"
        return True

    monkeypatch.setenv("BIDR_INFERENCE_DEVICE", "gpu:0")
    monkeypatch.setattr(runtime_check, "check_synthetic_export", check_export)

    assert model_cli.main(["doctor", "--device", "cpu", "--smoke"]) == 0
    assert "SETUP CHECK PASSED" in capsys.readouterr().out


def test_doctor_fails_when_requested_gpu_is_unavailable(monkeypatch, capsys):
    monkeypatch.setattr(model_cli, "_run_check", lambda *args, **kwargs: 0)
    monkeypatch.setenv("BIDR_INFERENCE_DEVICE", "gpu:0")

    def unavailable(*, device):
        assert device == "gpu:0"
        raise RuntimeError("GPU is unavailable")

    monkeypatch.setattr(runtime_check, "check_inference_runtime", unavailable)

    assert model_cli.main(["doctor"]) == 1
    assert "Check that PaddleOCR and PyTorch can use the requested device" in capsys.readouterr().err


def test_model_install_cli_uses_explicit_installer(
    monkeypatch,
    tmp_path,
    capsys,
):
    selected_dir = tmp_path / "models"

    class FakeManifest:
        expected_size = 123

    class FakeInstaller:
        def __init__(
            self,
            *,
            models_dir,
            manifest,
        ):
            assert models_dir == selected_dir.resolve()
            assert isinstance(manifest, FakeManifest)

        def install(self, *, repair):
            assert repair
            return SimpleNamespace(
                results=(
                    SimpleNamespace(
                        action="installed",
                        name="Tiny Model",
                        path=selected_dir / "tiny",
                    ),
                )
            )

    monkeypatch.setattr(
        model_cli,
        "load_model_manifest",
        FakeManifest,
    )
    monkeypatch.setattr(
        model_cli,
        "ModelInstaller",
        FakeInstaller,
    )

    result = model_cli.main(
        [
            "install",
            "--models-dir",
            str(selected_dir),
            "--repair",
        ]
    )

    assert result == 0
    output = capsys.readouterr()
    assert "MODEL INSTALLATION PASSED" in output.out
    assert "Normal sanitization remains offline" in output.out
