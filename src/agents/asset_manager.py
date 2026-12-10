"""Phase 3 & 6: Automatic Asset Manager (Icons, Images, Diagrams, Cache & License Tracking)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any
import urllib.parse

import httpx

from src.config import BASE_DIR
from src.cost_logger import log_api_call

ASSETS_ROOT = BASE_DIR / "assets"
ASSET_DIRS = (
    "icons",
    "sound-effects",
    "music",
    "images",
    "stock-footage",
    "generated-images",
    "generated-ui",
    "diagrams",
    "fonts",
)
CATALOG_FILE = ASSETS_ROOT / "asset_catalog.json"

# Map common tech/business concepts to Lucide open-source SVG icon names (MIT License)
CONCEPT_TO_LUCIDE: dict[str, str] = {
    "code": "code-2",
    "python": "terminal",
    "terminal": "terminal",
    "ai": "sparkles",
    "agent": "bot",
    "bot": "bot",
    "database": "database",
    "sql": "database",
    "web": "globe",
    "website": "globe",
    "browser": "app-window",
    "mobile": "smartphone",
    "app": "smartphone",
    "chart": "trending-up",
    "finance": "bar-chart-3",
    "money": "indian-rupee",
    "security": "shield-check",
    "lock": "lock",
    "api": "webhook",
    "cloud": "cloud",
    "server": "server",
    "speed": "zap",
    "fast": "zap",
    "automation": "workflow",
    "workflow": "git-branch",
    "check": "check-circle-2",
    "error": "alert-triangle",
    "mail": "mail",
    "message": "message-square",
}


def ensure_asset_dirs() -> dict[str, Path]:
    """Create organized asset subdirectories and return their Paths."""
    out: dict[str, Path] = {}
    for name in ASSET_DIRS:
        p = ASSETS_ROOT / name
        p.mkdir(parents=True, exist_ok=True)
        out[name] = p
    return out


def _load_catalog() -> dict[str, Any]:
    if CATALOG_FILE.exists():
        try:
            return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"assets": {}}


def _save_catalog(cat: dict[str, Any]) -> None:
    ASSETS_ROOT.mkdir(parents=True, exist_ok=True)
    CATALOG_FILE.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")


def _fallback_svg_icon(concept: str) -> str:
    """Clean geometric inline SVG icon fallback when offline."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 12h8M12 8v8"/></svg>'
    )


def get_svg_icon(concept: str) -> str:
    """Fetch & cache an open-source Lucide SVG icon (MIT License) for a concept, avoiding duplicate downloads."""
    dirs = ensure_asset_dirs()
    key = re.sub(r"[^a-z0-9]+", "", (concept or "code").lower())
    icon_name = "sparkles"
    for k, v in CONCEPT_TO_LUCIDE.items():
        if k in key:
            icon_name = v
            break

    svg_path = dirs["icons"] / f"{icon_name}.svg"
    if svg_path.exists() and svg_path.stat().st_size > 40:
        return svg_path.read_text(encoding="utf-8", errors="ignore")

    url = f"https://cdn.jsdelivr.net/npm/lucide-static@0.460.0/icons/{urllib.parse.quote(icon_name)}.svg"
    try:
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.is_success and "<svg" in resp.text:
                svg_txt = re.sub(r'class="[^"]*"', "", resp.text).strip()
                svg_path.write_text(svg_txt, encoding="utf-8")
                cat = _load_catalog()
                cat["assets"][f"icon:{icon_name}"] = {
                    "path": str(svg_path),
                    "source": url,
                    "license": "MIT (Lucide Icons)",
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                }
                _save_catalog(cat)
                log_api_call("lucide_cdn", "fetch_svg_icon", model=icon_name, cost_usd=0.0, status="ok")
                return svg_txt
    except Exception:
        pass
    return _fallback_svg_icon(concept)
