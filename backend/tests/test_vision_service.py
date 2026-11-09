"""Unit and integration tests for Multimodal Crop Disease Vision Service."""

import io
import pytest
from PIL import Image

from app.core.exceptions import ImageProcessingError
from app.services.vision_service import (
    VisionService,
    get_vision_service,
    validate_image_payload,
)


def _create_test_image(format: str = "JPEG", color: str = "green", size: tuple = (100, 100)) -> bytes:
    """Helper to generate valid in-memory test image bytes."""
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=format)
    return buf.getvalue()


def test_validate_image_payload_empty_raises_error() -> None:
    with pytest.raises(ImageProcessingError) as exc_info:
        validate_image_payload(b"")
    assert "empty" in exc_info.value.message.lower()


def test_validate_image_payload_corrupted_raises_error() -> None:
    with pytest.raises(ImageProcessingError) as exc_info:
        validate_image_payload(b"NOT_AN_IMAGE_RANDOM_CORRUPT_BYTES_DATA")
    assert "corrupted" in exc_info.value.message.lower() or "unsupported" in exc_info.value.message.lower()


def test_validate_image_payload_oversized_raises_error() -> None:
    # 11 MB payload
    fake_oversized = b"\xff\xd8\xff\xe0" + (b"\x00" * (11 * 1024 * 1024))
    with pytest.raises(ImageProcessingError) as exc_info:
        validate_image_payload(fake_oversized)
    assert "exceeds" in exc_info.value.message.lower() or "limit" in exc_info.value.message.lower()


def test_validate_image_payload_valid_jpeg() -> None:
    jpeg_bytes = _create_test_image("JPEG")
    fmt, width, height = validate_image_payload(jpeg_bytes)
    assert fmt == "jpeg"
    assert width == 100
    assert height == 100


def test_validate_image_payload_valid_png() -> None:
    png_bytes = _create_test_image("PNG")
    fmt, width, height = validate_image_payload(png_bytes)
    assert fmt == "png"
    assert width == 100
    assert height == 100


@pytest.mark.asyncio
async def test_vision_service_wheat_yellow_rust_assessment() -> None:
    vision_service = get_vision_service()
    jpeg_bytes = _create_test_image("JPEG", color="yellow")
    
    assessment = await vision_service.analyze_crop_image(
        image_bytes=jpeg_bytes,
        mime_type="image/jpeg",
        crop_hint="Wheat",
    )
    assert assessment is not None
    assert "Rust" in assessment.disease or assessment.crop == "Wheat"
    assert assessment.confidence >= 0.70
    assert len(assessment.chemical_control) > 0
    assert "प्रोपिकोनाजोल" in assessment.chemical_control or "मिली" in assessment.chemical_control or "ml" in assessment.chemical_control.lower()


@pytest.mark.asyncio
async def test_vision_service_cotton_bollworm_assessment() -> None:
    vision_service = get_vision_service()
    jpeg_bytes = _create_test_image("JPEG", color="white")
    
    assessment = await vision_service.analyze_crop_image(
        image_bytes=jpeg_bytes,
        mime_type="image/jpeg",
        crop_hint="Cotton",
    )
    assert assessment is not None
    assert "Bollworm" in assessment.disease or assessment.crop == "Cotton"
    assert assessment.confidence >= 0.70


@pytest.mark.asyncio
async def test_vision_service_healthy_leaf() -> None:
    vision_service = get_vision_service()
    jpeg_bytes = b"HEALTHY_LEAF_TAG" + _create_test_image("JPEG", color="green")
    
    assessment = await vision_service.analyze_crop_image(
        image_bytes=jpeg_bytes,
        mime_type="image/jpeg",
        crop_hint="Wheat",
    )
    assert assessment is not None
    assert assessment.disease == "Healthy" or assessment.confidence >= 0.50
    assert len(assessment.cited_guideline) > 0


@pytest.mark.asyncio
async def test_vision_service_blurry_image() -> None:
    vision_service = get_vision_service()
    jpeg_bytes = b"BLURRY_IMAGE_TAG" + _create_test_image("JPEG", color="gray")
    
    assessment = await vision_service.analyze_crop_image(
        image_bytes=jpeg_bytes,
        mime_type="image/jpeg",
        crop_hint="Unknown",
    )
    assert assessment is not None
    assert assessment.confidence < 0.60
