"""Dynamic Official Logo & Tech Icon Resolver (caches official Simple Icons / Devicon SVGs locally)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx

from src.config import BASE_DIR

LOGOS_DIR = BASE_DIR / "assets" / "logos"
LOGOS_DIR.mkdir(parents=True, exist_ok=True)

# Canonical Simple Icons slug aliases for common tech/brand names (any unknown name is auto-slugified dynamically)
_SLUG_ALIASES: dict[str, tuple[str, str]] = {
    "react": ("react", "#61DAFB"),
    "react.js": ("react", "#61DAFB"),
    "reactjs": ("react", "#61DAFB"),
    "next.js": ("nextdotjs", "#000000"),
    "nextjs": ("nextdotjs", "#000000"),
    "node.js": ("nodedotjs", "#5FA04E"),
    "nodejs": ("nodedotjs", "#5FA04E"),
    "express": ("express", "#000000"),
    "express.js": ("express", "#000000"),
    "python": ("python", "#3776AB"),
    "fastapi": ("fastapi", "#009688"),
    "django": ("django", "#092E20"),
    "postgresql": ("postgresql", "#4169E1"),
    "postgres": ("postgresql", "#4169E1"),
    "mysql": ("mysql", "#4479A1"),
    "mongodb": ("mongodb", "#47A248"),
    "redis": ("redis", "#FF4438"),
    "supabase": ("supabase", "#3ECF8E"),
    "docker": ("docker", "#2496ED"),
    "kubernetes": ("kubernetes", "#326CE5"),
    "github": ("github", "#181717"),
    "git": ("git", "#F05032"),
    "aws": ("amazonwebservices", "#FF9900"),
    "google cloud": ("googlecloud", "#4285F4"),
    "gcp": ("googlecloud", "#4285F4"),
    "azure": ("microsoftazure", "#0078D4"),
    "openai": ("openai", "#412991"),
    "chatgpt": ("openai", "#412991"),
    "gemini": ("googlegemini", "#8E75B2"),
    "claude": ("anthropic", "#D97757"),
    "anthropic": ("anthropic", "#D97757"),
    "angular": ("angular", "#DD0031"),
    "vue": ("vuedotjs", "#4FC08D"),
    "vue.js": ("vuedotjs", "#4FC08D"),
    "typescript": ("typescript", "#3178C6"),
    "javascript": ("javascript", "#F7DF1E"),
    "tailwind": ("tailwindcss", "#06B6D4"),
    "tailwindcss": ("tailwindcss", "#06B6D4"),
    "graphql": ("graphql", "#E10098"),
    "instagram": ("instagram", "#E4405F"),
    "youtube": ("youtube", "#FF0000"),
    "linkedin": ("linkedin", "#0A66C2"),
    "tiktok": ("tiktok", "#000000"),
    "twitter": ("x", "#000000"),
    "x": ("x", "#000000"),
    "whatsapp": ("whatsapp", "#25D366"),
    "telegram": ("telegram", "#26A5E4"),
    "discord": ("discord", "#5865F2"),
    "reddit": ("reddit", "#FF4500"),
    "pinterest": ("pinterest", "#BD081C"),
    "figma": ("figma", "#F24E1E"),
    "canva": ("canva", "#00C4CC"),
    "framer": ("framer", "#0055FF"),
    "webflow": ("webflow", "#146EF5"),
    "dribbble": ("dribbble", "#EA4C89"),
    "shopify": ("shopify", "#7AB55C"),
    "notion": ("notion", "#000000"),
    "slack": ("slack", "#4A154B"),
    "pytorch": ("pytorch", "#EE4C2C"),
    "tensorflow": ("tensorflow", "#FF6F00"),
    "hugging face": ("huggingface", "#FFD21E"),
    "huggingface": ("huggingface", "#FFD21E"),
    "stripe": ("stripe", "#635BFF"),
    "vercel": ("vercel", "#000000"),
    "n8n": ("n8n", "#EA4B71"),
}


def _normalize_slug(name: str) -> tuple[str, str]:
    low = (name or "").strip().lower()
    if low in _SLUG_ALIASES:
        return _SLUG_ALIASES[low]
    clean = re.sub(r"[^a-z0-9]+", "", low)
    if clean in _SLUG_ALIASES:
        return _SLUG_ALIASES[clean]
    return clean or "code", "#007BFF"


def get_official_logo_svg(entity_name: str, is_dark: bool = False) -> dict[str, Any]:
    """Fetch & cache the official SVG logo for any named technology/brand dynamically."""
    slug, brand_hex = _normalize_slug(entity_name)
    cache_path = LOGOS_DIR / f"{slug}.svg"
    svg_text = ""

    if cache_path.exists() and cache_path.stat().st_size > 100:
        svg_text = cache_path.read_text(encoding="utf-8", errors="ignore")
    else:
        urls = (
            f"https://cdn.simpleicons.org/{slug}",
            f"https://cdn.jsdelivr.net/gh/devicons/devicon/icons/{slug}/{slug}-original.svg",
        )
        for url in urls:
            try:
                resp = httpx.get(url, timeout=8.0, follow_redirects=True)
                if resp.is_success and "<svg" in resp.text:
                    svg_text = resp.text.strip()
                    cache_path.write_text(svg_text, encoding="utf-8")
                    break
            except Exception:
                continue

    if not svg_text:
        return {"found": False, "name": entity_name, "slug": slug, "svg": ""}

    # Ensure crisp sizing & high-contrast fill on dark Navy vs light Cream cards
    fill_color = "#ffffff" if (is_dark and brand_hex in ("#000000", "#181717", "#092E20")) else brand_hex
    styled = re.sub(r"<svg\b", f'<svg width="40" height="40" fill="{fill_color}"', svg_text, count=1)
    return {
        "found": True,
        "name": entity_name,
        "slug": slug,
        "color": fill_color,
        "cache_path": str(cache_path),
        "svg": styled,
    }


def extract_named_technologies(text: str) -> list[str]:
    """Discover all named technologies/brands in a sentence (case-insensitive, word-boundary safe)."""
    found: list[str] = []
    low = (text or "").lower()
    for key in _SLUG_ALIASES:
        pat = r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])"
        if re.search(pat, low):
            canon = _SLUG_ALIASES[key][0]
            if not any(_SLUG_ALIASES.get(f.lower(), (f.lower(),))[0] == canon for f in found):
                found.append(key.title() if "." not in key else key)
    return found
