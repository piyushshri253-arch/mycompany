"""Loads markdown knowledge base files from knowledge/."""

from pathlib import Path
from src.config import KNOWLEDGE_DIR


def load_knowledge_base() -> dict[str, str]:
    """Read all markdown files in knowledge/ into a dict keyed by stem name."""
    knowledge: dict[str, str] = {}
    if not KNOWLEDGE_DIR.exists():
        return knowledge
    for md_file in sorted(KNOWLEDGE_DIR.glob("*.md")):
        knowledge[md_file.stem] = md_file.read_text(encoding="utf-8").strip()
    return knowledge


def format_knowledge_context(knowledge: dict[str, str], keys: list[str] | None = None) -> str:
    """Format selected knowledge sections into a single prompt context string."""
    selected = keys if keys else list(knowledge.keys())
    parts: list[str] = []
    for key in selected:
        if key in knowledge:
            parts.append(f"=== {key.upper()} ===\n{knowledge[key]}")
    return "\n\n".join(parts)
