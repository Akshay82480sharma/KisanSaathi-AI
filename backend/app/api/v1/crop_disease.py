"""Crop Disease Diagnosis Vision Router.

Provides multipart crop photo upload and ICAR-grounded multimodal plant pathology diagnostics.
"""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.core.exceptions import ImageProcessingError
from app.services.vision_service import (
    CropDiseaseAssessment,
    VisionService,
    get_vision_service,
)

router = APIRouter()


@router.post(
    "",
    response_model=CropDiseaseAssessment,
    summary="Diagnose crop leaf disease from image",
    status_code=status.HTTP_200_OK,
    responses={
        200: {
            "description": "Successful diagnostic assessment with ICAR-grounded recommendations.",
            "model": CropDiseaseAssessment,
        },
        400: {
            "description": "Corrupted or unsupported image file, or empty payload.",
        },
        422: {
            "description": "Validation error (e.g. missing required 'image' multipart field).",
        },
    },
)
async def diagnose_crop_disease(
    image: UploadFile = File(..., description="Crop leaf photograph (JPEG/PNG/WebM)"),
    crop_hint: Optional[str] = Form(None, description="Optional farmer crop hint (e.g. Cotton, Wheat)"),
    vision_service: VisionService = Depends(get_vision_service),
) -> CropDiseaseAssessment:
    """Analyze crop leaf photo, identify pathology and pathogen, and recommend organic/chemical controls."""
    content = await image.read()
    filename = image.filename or "leaf.jpg"
    mime_type = image.content_type or "image/jpeg"

    if len(content) == 0:
        raise ImageProcessingError("Empty image payload received.", status_code=400)

    return await vision_service.analyze_crop_image(
        image_bytes=content,
        filename=filename,
        mime_type=mime_type,
        crop_hint=crop_hint,
    )
