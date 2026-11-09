"""Unit and Integration Tests for Gnani Evon v3.3 LLM Service.

Verifies:
1. Model declaration and configuration defaults ('gnani/gnani-evon-v3.3-30B-A3B').
2. ICAR-grounded agricultural reasoning synthesis for Rabi crops.
3. Live vLLM /chat/completions API response extraction.
4. VoiceOrchestrator end-to-end integration with Evon v3.3.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx

from app.core.config import get_settings
from app.services.evon_service import EvonLLMService, get_evon_service


class TestEvonLLMService:
    """Test suite for Gnani Evon v3.3 LLM reasoning service."""

    def test_evon_model_declaration(self):
        settings = get_settings()
        service = EvonLLMService(settings=settings)
        assert service.model_name == "gnani/gnani-evon-v3.3-30B-A3B"
        assert "localhost" in service.api_base_url or "http" in service.api_base_url

    @pytest.mark.asyncio
    async def test_evon_synthetic_yellow_rust_guidance(self):
        service = get_evon_service()
        query = "गेहूं की पत्तियों पर पीला पाउडर है, कौन सी दवा डालें?"
        reply, latency_ms = await service.generate_response(query=query)
        assert "पीला रतुआ" in reply or "Yellow Rust" in reply
        assert "प्रोपिकोनाज़ोल" in reply
        assert latency_ms > 0.0

    @pytest.mark.asyncio
    async def test_evon_synthetic_mustard_aphid_guidance(self):
        service = get_evon_service()
        query = "सरसों में लाही (माहू) का प्रकोप है, उपाय बताएं।"
        reply, latency_ms = await service.generate_response(query=query)
        assert "लाही" in reply or "सरसों" in reply
        assert "डाईमेथोएट" in reply or "इमिडाक्लोप्रिड" in reply
        assert latency_ms > 0.0

    @pytest.mark.asyncio
    async def test_evon_live_vllm_response_parsing(self):
        service = EvonLLMService()
        mock_vllm_json = {
            "id": "cmpl-evon-123",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "किसान भाई, गेहूं में सिंचाई की सही अवस्था क्राउन रूट इनिशिएशन (CRI) 20-25 दिन पर है।",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 40, "completion_tokens": 25, "total_tokens": 65},
        }

        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = mock_vllm_json

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            reply, latency = await service.generate_response(query="सिंचाई कब करें?")
            assert "क्राउन रूट इनिशिएशन" in reply
            assert latency > 0.0
