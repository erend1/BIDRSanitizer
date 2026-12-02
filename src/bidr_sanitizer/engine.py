from __future__ import annotations

from pathlib import Path

from bidr_sanitizer.config import (
    YUNET_MODEL_PATH,
)
from bidr_sanitizer.ocr.paddle_adapter import (
    PaddleOCRAdapter,
)
from bidr_sanitizer.pipeline import (
    SanitizationResult,
    sanitize_and_verify_image,
)
from bidr_sanitizer.redaction import ImageOutputTransform
from bidr_sanitizer.review.image_workflow import (
    analyze_image_for_review,
    export_reviewed_image,
)
from bidr_sanitizer.review.models import (
    ImageReviewPlan,
    ImageSanitizerSettings,
    ReviewedImageExportResult,
)
from bidr_sanitizer.recognizers.semantic.gliner_adapter import (
    GLiNERPIIRecognizer,
)
from bidr_sanitizer.vision.signature_yolos import (
    YOLOSSignatureDetector,
)
from bidr_sanitizer.vision.yunet import (
    YuNetFaceDetector,
)


class OfflineImageSanitizer:
    """
    Complete local/offline sanitizer for PNG/JPEG images.

    Models are initialized once and reused for every image processed
    by this object.
    """

    def __init__(self, *, device: str | None = None) -> None:
        self._ocr = PaddleOCRAdapter(device=device)
        try:
            self._semantic_recognizer = GLiNERPIIRecognizer(device=device)
            self._face_detector = YuNetFaceDetector(YUNET_MODEL_PATH)
            self._signature_detector = YOLOSSignatureDetector(device=device)
        except Exception:
            self._ocr.close()
            raise

    @property
    def ocr_device(self) -> str:
        return self._ocr.device

    @property
    def semantic_recognizer(
        self
    ):
        return self._semantic_recognizer
    
    def sanitize(
        self,
        input_path: str | Path,
        output_path: str | Path,
        *,
        margin: int = 5,
        max_redaction_passes: int = 3,
        output_transform: ImageOutputTransform | None = None,
    ) -> SanitizationResult:

        return sanitize_and_verify_image(
            input_path=input_path,
            output_path=output_path,
            margin=margin,
            ocr=self._ocr,
            semantic_recognizer=(
                self._semantic_recognizer
            ),
            face_detector=(
                self._face_detector
            ),
            signature_detector=(
                self._signature_detector
            ),
            max_redaction_passes=(
                max_redaction_passes
            ),
            output_transform=output_transform,
        )

    def analyze_for_review(
        self,
        input_path: str | Path,
        *,
        settings: ImageSanitizerSettings | None = None,
    ) -> ImageReviewPlan:
        return analyze_image_for_review(
            input_path,
            ocr=self._ocr,
            settings=settings,
            semantic_recognizer=self._semantic_recognizer,
            face_detector=self._face_detector,
            signature_detector=self._signature_detector,
        )

    def export_reviewed(
        self,
        input_path: str | Path,
        output_path: str | Path,
        plan: ImageReviewPlan,
        *,
        output_transform: ImageOutputTransform | None = None,
    ) -> ReviewedImageExportResult:
        return export_reviewed_image(
            input_path,
            output_path,
            plan,
            ocr=self._ocr,
            semantic_recognizer=self._semantic_recognizer,
            face_detector=self._face_detector,
            signature_detector=self._signature_detector,
            output_transform=output_transform,
        )

    def close(self) -> None:
        close = getattr(self._ocr, "close", None)
        if callable(close):
            close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
