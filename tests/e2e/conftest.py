"""Pytest fixtures and configuration for KisanSaathi-AI E2E Test Suite.
Provides async HTTP client configured for live server, in-process FastAPI app, or contract mock.
Includes deterministic audio and image synthetic generators.
"""

import io
import os
import struct
import sys
import wave
from pathlib import Path
from typing import AsyncGenerator
from PIL import Image

# Ensure project repository root is always in sys.path regardless of runner entrypoint
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Configure test environment variables for E2E test runs
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("INTEGRITY_MODE", "test")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from tests.e2e.mock_server import mock_app

# Ensure backend directory is in sys.path so app.* modules resolve for FastAPI
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Provides an asynchronous HTTP client configured for the selected E2E execution target.
    Options via E2E_TARGET env var:
    - 'live': Connects to running server at TEST_BASE_URL (default: http://127.0.0.1:8000)
    - 'app': Connects in-process to backend.app.main:app via ASGITransport
    - 'mock': Connects to the grounded contract reference mock_app (default)
    """
    target = os.getenv("E2E_TARGET", "mock").lower().strip()
    base_url = os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

    if target == "live":
        async with AsyncClient(base_url=base_url, timeout=30.0) as ac:
            yield ac
    elif target == "app":
        # Ensure backend directory is explicitly in sys.path before app import
        if str(BACKEND_DIR) not in sys.path:
            sys.path.insert(0, str(BACKEND_DIR))
        try:
            from backend.app.main import app as real_app
            from backend.app.db.session import engine, init_db
        except ImportError:
            from app.main import app as real_app
            from app.db.session import engine, init_db

        await init_db(engine)

        transport = ASGITransport(app=real_app)
        async with AsyncClient(transport=transport, base_url="http://testserver", timeout=30.0) as ac:
            yield ac
    else:  # default mock
        transport = ASGITransport(app=mock_app)
        async with AsyncClient(transport=transport, base_url="http://testserver", timeout=30.0) as ac:
            yield ac


@pytest.fixture
def valid_pcm_wav_bytes() -> bytes:
    """Generate a valid 16kHz 16-bit mono PCM WAV audio buffer (~1.5s duration)."""
    buf = io.BytesIO()
    sample_rate = 16000
    duration_sec = 1.5
    num_frames = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        # Write valid PCM audio frames
        wf.writeframes(struct.pack(f"<{num_frames}h", *([0] * num_frames)))
    return buf.getvalue()


@pytest.fixture
def oversized_wav_bytes() -> bytes:
    """Generate a WAV audio buffer exceeding 30s limit (>1MB payload)."""
    buf = io.BytesIO()
    sample_rate = 16000
    duration_sec = 35.0  # 35 seconds > 30s limit
    num_frames = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{num_frames}h", *([0] * num_frames)))
    return buf.getvalue()


@pytest.fixture
def valid_webm_bytes() -> bytes:
    """Generate a dummy WebM container binary buffer with EBML header."""
    # WebM EBML header signature: 1A 45 DF A3
    header = b"\x1a\x45\xdf\xa3\x01\x00\x00\x00\x1f\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04\x42\xf3\x81\x08\x42\x82\x84webm"
    data = b"\x00" * 4096
    return header + data


@pytest.fixture
def corrupted_audio_bytes() -> bytes:
    """Generate corrupted non-audio binary sequence."""
    return b"NOT_AN_AUDIO_FILE_JUST_RANDOM_CORRUPT_BYTES_0123456789!@#$%^&*"


@pytest.fixture
def empty_audio_bytes() -> bytes:
    """Generate empty 0-byte audio buffer."""
    return b""


@pytest.fixture
def valid_diseased_leaf_image_bytes() -> bytes:
    """Generate valid JPEG image representing a crop leaf with symptoms."""
    img = Image.new("RGB", (200, 200), color=(180, 160, 40))  # Yellowish tint for rust
    buf = io.BytesIO()
    img.save(buf, format="JPEG", comment=b"MOCK_LEAF_IMAGE: Yellow Rust on Wheat")
    return buf.getvalue()


@pytest.fixture
def valid_healthy_leaf_image_bytes() -> bytes:
    """Generate valid JPEG image tagged as healthy crop leaf."""
    img = Image.new("RGB", (200, 200), color=(34, 139, 34))  # Forest green
    buf = io.BytesIO()
    img.save(buf, format="JPEG", comment=b"HEALTHY_LEAF_TAG: Healthy Wheat")
    return buf.getvalue()


@pytest.fixture
def unreadable_leaf_image_bytes() -> bytes:
    """Generate blurry/unreadable image tagged with BLURRY_IMAGE_TAG."""
    img = Image.new("RGB", (50, 50), color=(100, 100, 100))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", comment=b"BLURRY_IMAGE_TAG: Out of focus")
    return buf.getvalue()


@pytest.fixture
def non_plant_image_bytes() -> bytes:
    """Generate non-crop photo tagged with NON_PLANT_IMAGE_TAG."""
    img = Image.new("RGB", (150, 150), color=(200, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", comment=b"NON_PLANT_IMAGE_TAG: Tractor machine")
    return buf.getvalue()


@pytest.fixture
def corrupted_image_bytes() -> bytes:
    """Generate corrupted image with truncated header."""
    return b"\xff\xd8\xff\xe0CORRUPTED_TRUNCATED_IMAGE_DATA_XYZ"
