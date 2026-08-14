from __future__ import annotations

from pathlib import Path


def test_ci_has_no_public_live_secret_names() -> None:
    text = Path(".github/workflows/ci.yml").read_text()
    for name in ("PUBLIC_API_KEY", "PUBLIC_SECRET", "PUBLIC_LIVE_TOKEN", "BROKER_WRITE_TOKEN"):
        # names may appear in the prohibition check list; must not be assigned as secrets
        assert "secrets." not in text.lower() or name not in text.split("secrets")[-1]
    assert "LIVE_TRADING_ENABLED: \"false\"" in text or "LIVE_TRADING_ENABLED: 'false'" in text
    assert "TRADING_MODE: BACKTEST" in text
