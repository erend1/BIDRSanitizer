import pytest

from bidr_sanitizer.models import DetectionType
from bidr_sanitizer.recognizers.structured import (
    recognize_structured_pii,
)


def test_combined_recognizer_detects_multiple_pii_types():
    text = """
    T.C. Kimlik No: 12345678901
    Telefon: +90 532 123 45 67
    E-posta: name.surname@rumeli.edu.tr
    """

    detections = recognize_structured_pii(text)

    detected_types = {
        detection.detection_type
        for detection in detections
    }

    assert DetectionType.TCKN in detected_types
    assert DetectionType.PHONE in detected_types
    assert DetectionType.EMAIL in detected_types


def test_combined_results_are_sorted_by_position():
    text = """
    Mail: person@example.com
    Telefon: 0532 123 45 67
    """

    detections = recognize_structured_pii(text)

    starts = [
        detection.span.start
        for detection in detections
    ]

    assert starts == sorted(starts)


def test_detector_does_not_store_sensitive_text():
    text = "Telefon: 0532 123 45 67"

    detections = recognize_structured_pii(text)

    assert len(detections) == 1

    detection = detections[0]

    assert not hasattr(detection, "text")
    assert not hasattr(detection, "value")
    assert not hasattr(detection, "matched_text")


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("Öğrenci No: SYN-2048-001", "SYN-2048-001"),
        ("ÖĞRENCİ NUMARASI\r\n   2048 001", "2048 001"),
        ("Ogrenci No. AB24 / 001", "AB24 / 001"),
    ],
)
def test_labelled_student_id_uses_only_the_value_span(text, value):
    (detection,) = recognize_structured_pii(text)

    assert detection.detection_type == DetectionType.STUDENT_ID
    assert text[detection.span.start:detection.span.end] == value


@pytest.mark.parametrize(
    "text",
    [
        "Belge No: SYN-2048-001",
        "Öğrenci No: Belirtilmedi",
        "Öğrenci No\nFaaliyet tarihi: 2048",
    ],
)
def test_unrelated_values_are_not_student_ids(text):
    assert recognize_structured_pii(text) == []
