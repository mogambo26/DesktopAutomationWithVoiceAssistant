import pytest
from unittest.mock import MagicMock
from sutradhar.voice.service import VoiceService

def test_voice_service_init():
    # Mock engine and its dependencies
    engine = MagicMock()
    engine.bus = MagicMock()
    engine.store = MagicMock()
    engine.store.base = MagicMock()
    engine.settings = {}
    engine.is_online = lambda: False

    # Initialize VoiceService
    # This might fail if it tries to access real filesystem or audio hardware
    try:
        service = VoiceService(engine)
        assert service is not None
    except Exception as e:
        pytest.fail(f"VoiceService initialization failed: {e}")
