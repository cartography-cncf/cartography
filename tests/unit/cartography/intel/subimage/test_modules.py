from unittest.mock import MagicMock

from cartography.intel.subimage.modules import get


def test_get_reads_modules_envelope():
    # Regression: GET /api/modules/config returns {"modules": {...}}; get() must
    # unwrap it, or transform() loads one module named "modules".
    api_session = MagicMock()
    api_session.get.return_value.json.return_value = {
        "modules": {
            "aws": {"is_configured": True},
            "gcp": {"is_configured": False},
        },
    }

    assert get(api_session, "https://app.example.com") == {
        "aws": {"is_configured": True},
        "gcp": {"is_configured": False},
    }
