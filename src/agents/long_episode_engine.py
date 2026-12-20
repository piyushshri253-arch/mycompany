"""Long-Form 16:9 YouTube Episode Engine: builds connected enterprise coding tutorials & auto-publishes."""

from __future__ import annotations

import asyncio
import html
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from src.agents.hyperframes_renderer import _run_hf, _synth_beats_audio, is_hyperframes_available
from src.agents.sound_designer import ensure_sound_library
from src.config import OUTPUT_DIR
from src.llm import call_llm_json, is_demo_mode

LONG_EP_DIR = OUTPUT_DIR / "long_episodes"
SERIES_STATE_FILE = OUTPUT_DIR / "long_series_state.json"
PRESENTER_IMG = Path(__file__).resolve().parent.parent / "assets" / "char_3d_presenter.jpg"

SERIES_CURRICULUM: list[dict[str, Any]] = [
    {
        "episode": 1,
        "slug": "ep01_architecture_setup",
        "title": "Build Production AI SaaS (Ep 1): Architecture, Folder Structure, .env & Docker Setup",
        "thumb_top": "EPISODE 01  •  PRODUCTION AI SAAS",
        "thumb_h1": "REAL SYSTEM SETUP",
        "thumb_h2": "Architecture + Docker",
        "stack": ["FastAPI", "PostgreSQL 16", "Redis 7", "Next.js 15"],
        "goal": "Set up a company-grade monorepo structure, Python virtualenv, pinned dependencies, .env secrets, and Docker Compose for Postgres + Redis.",
    },
    {
        "episode": 2,
        "slug": "ep02_postgres_models_migrations",
        "title": "Build Production AI SaaS (Ep 2): PostgreSQL Schema, Async SQLAlchemy & Alembic",
        "thumb_top": "EPISODE 02  •  PRODUCTION AI SAAS",
        "thumb_h1": "DATABASE SCHEMA",
        "thumb_h2": "Postgres + Alembic",
        "stack": ["PostgreSQL", "SQLAlchemy 2.0", "Alembic", "AsyncPG"],
        "goal": "Design multi-tenant Lead & Audit tables with Async SQLAlchemy 2.0 and run versioned Alembic migrations.",
    },
    {
        "episode": 3,
        "slug": "ep03_fastapi_redis_queue",
        "title": "Build Production AI SaaS (Ep 3): FastAPI Endpoints & Non-Blocking Redis Queue",
        "thumb_top": "EPISODE 03  •  PRODUCTION AI SAAS",
        "thumb_h1": "ZERO-LATENCY API",
        "thumb_h2": "FastAPI + Redis Queue",
        "stack": ["FastAPI", "Pydantic v2", "Redis 7", "Uvicorn"],
        "goal": "Build validated FastAPI ingestion endpoints that push payloads into Redis in <40ms without blocking HTTP requests.",
    },
    {
        "episode": 4,
        "slug": "ep04_ai_worker_triaging",
        "title": "Build Production AI SaaS (Ep 4): Background AI Worker, Structured Output & Retries",
        "thumb_top": "EPISODE 04  •  PRODUCTION AI SAAS",
        "thumb_h1": "AI TRIAGE WORKER",
        "thumb_h2": "Celery + LLM JSON",
        "stack": ["Celery", "OpenAI / Groq", "Pydantic", "Postgres"],
        "goal": "Implement background workers that consume Redis jobs, classify lead urgency with strict JSON schemas, and persist enriched records.",
    },
    {
        "episode": 5,
        "slug": "ep05_realtime_websockets",
        "title": "Build Production AI SaaS (Ep 5): Real-Time WebSockets & Slack/Webhook Dispatch",
        "thumb_top": "EPISODE 05  •  PRODUCTION AI SAAS",
        "thumb_h1": "REAL-TIME STREAM",
        "thumb_h2": "WebSockets + Alerts",
        "stack": ["WebSockets", "Redis Pub/Sub", "FastAPI", "Slack API"],
        "goal": "Broadcast live triaged leads over Redis Pub/Sub and WebSockets to connected dashboards and Slack channels.",
    },
    {
        "episode": 6,
        "slug": "ep06_nextjs15_enterprise_ui",
        "title": "Build Production AI SaaS (Ep 6): Next.js 15 App Router & Enterprise LeadOps UI",
        "thumb_top": "EPISODE 06  •  PRODUCTION AI SAAS",
        "thumb_h1": "ENTERPRISE FRONTEND",
        "thumb_h2": "Next.js 15 + Shadcn",
        "stack": ["Next.js 15", "TypeScript", "Tailwind", "Shadcn UI"],
        "goal": "Build a clean Linear/Vercel-style Next.js 15 dashboard with server actions, live status table, and optimistic updates.",
    },
    {
        "episode": 7,
        "slug": "ep07_testing_observability",
        "title": "Build Production AI SaaS (Ep 7): Pytest Integration Tests, Healthchecks & Logging",
        "thumb_top": "EPISODE 07  •  PRODUCTION AI SAAS",
        "thumb_h1": "PRODUCTION QA",
        "thumb_h2": "Pytest + Structured Logs",
        "stack": ["Pytest", "HTTPX", "JSON Logs", "Docker"],
        "goal": "Write automated integration tests for API + Redis + DB flows and add structured JSON logging and health probes.",
    },
    {
        "episode": 8,
        "slug": "ep08_docker_cloud_deploy",
        "title": "Build Production AI SaaS (Ep 8): Multi-Stage Docker Build & Cloud Deployment",
        "thumb_top": "EPISODE 08  •  PRODUCTION AI SAAS",
        "thumb_h1": "SHIP TO PRODUCTION",
        "thumb_h2": "Docker + CI/CD Live",
        "stack": ["Docker", "GitHub Actions", "Nginx", "Cloud"],
        "goal": "Package backend and frontend with multi-stage Dockerfiles, CI checks, and deploy live to production.",
    },
]


def load_series_state() -> dict[str, Any]:
    """Load persistent long-video episode progression state."""
    if SERIES_STATE_FILE.exists():
        try:
            return json.loads(SERIES_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"series_name": "LeadOps AI — Production SaaS", "next_episode": 1, "published": []}


def save_series_state(state: dict[str, Any]) -> None:
    """Persist long-video episode progression state."""
    SERIES_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SERIES_STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _default_ep1_scenes() -> list[dict[str, Any]]:
    """Deterministic production-grade Episode 1 scenes (Setup, File Tree, Dependencies, .env, Docker)."""
    return [
        {
            "chapter_title": "Intro & Production Architecture",
            "active_file": "README.md",
            "file_tree": ["leadops-ai/", "  backend/", "  frontend/", "  docker-compose.yml", "  README.md"],
            "code_lines": [
                "# LeadOps AI — Multi-Tenant SaaS",
                "Frontend : Next.js 15 (App Router)",
                "Backend  : FastAPI + Async SQLAlchemy",
                "Queue    : Redis 7 + Background Worker",
                "Database : PostgreSQL 16",
            ],
            "terminal_cmd": "tree -L 2 leadops-ai/",
            "terminal_out": "✓ 4 directories, 12 production modules mapped",
            "ui_mode": "architecture_flow",
            "ui_title": "LEADOPS AI • PRODUCTION TOPOLOGY",
            "spoken": "Aaj Episode 1 mein hum ek real company-grade AI SaaS platform, LeadOps AI, zero se build karna start kar rahe hain. Koi toy demo nahi — yeh exact stack startups production mein use karte hain!",
        },
        {
            "chapter_title": "Monorepo Folder Management",
            "active_file": "backend/app/__init__.py",
            "file_tree": ["leadops-ai/", "  backend/", "    app/", "      api/", "      models/", "      workers/", "    tests/"],
            "code_lines": [
                "mkdir -p leadops-ai/backend/app/{api,models,workers}",
                "mkdir -p leadops-ai/backend/tests",
                "mkdir -p leadops-ai/frontend",
                "cd leadops-ai/backend",
            ],
            "terminal_cmd": "mkdir -p backend/app/{api,models,workers} tests",
            "terminal_out": "✓ Clean separation: api/, models/, workers/, tests/",
            "ui_mode": "enterprise_table",
            "ui_title": "MODULE OWNERSHIP & RESPONSIBILITIES",
            "spoken": "Sabse pehle file management sahi hona zaroori hai. Hum backend ko clean layers mein divide kar rahe hain: api folder routes ke liye, models database tables ke liye, aur workers background AI jobs ke liye.",
        },
        {
            "chapter_title": "Python Virtualenv & Dependencies",
            "active_file": "backend/requirements.txt",
            "file_tree": ["backend/", "  .venv/", "  app/", "  requirements.txt", "  .env.example"],
            "code_lines": [
                "fastapi==0.115.6",
                "uvicorn[standard]==0.34.0",
                "sqlalchemy[asyncio]==2.0.36",
                "asyncpg==0.30.0",
                "redis==5.2.1",
                "pydantic-settings==2.7.0",
            ],
            "terminal_cmd": "python -m venv .venv && pip install -r requirements.txt",
            "terminal_out": "✓ Successfully installed fastapi-0.115.6 sqlalchemy-2.0.36 redis-5.2.1",
            "ui_mode": "terminal_checks",
            "ui_title": "PINNED DEPENDENCIES VERIFIED",
            "spoken": "Ab Python virtual environment banate hain aur exact pinned versions install karte hain — FastAPI, Async SQLAlchemy, AsyncPG aur Redis — taaki local aur production server par zero version conflict aaye.",
        },
        {
            "chapter_title": "Environment Config & Pydantic Settings",
            "active_file": "backend/app/config.py",
            "file_tree": ["backend/", "  app/", "    config.py", "    main.py", "  .env", "  requirements.txt"],
            "code_lines": [
                "from pydantic_settings import BaseSettings",
                "",
                "class Settings(BaseSettings):",
                "    DATABASE_URL: str",
                "    REDIS_URL: str = 'redis://localhost:6379/0'",
                "    OPENAI_API_KEY: str",
                "    class Config: env_file = '.env'",
                "",
                "settings = Settings()",
            ],
            "terminal_cmd": "python -c 'from app.config import settings; print(settings.REDIS_URL)'",
            "terminal_out": "✓ redis://localhost:6379/0  (Validated via Pydantic)",
            "ui_mode": "enterprise_form",
            "ui_title": "ENVIRONMENT & SECRETS VALIDATION",
            "spoken": "Ab credentials ko kabhi code mein hardcode nahi karna. Hum config dot py mein Pydantic BaseSettings use kar rahe hain, jo startup par hi dot env ki saari keys validate kar leta hai.",
        },
        {
            "chapter_title": "Docker Compose: PostgreSQL 16 & Redis 7",
            "active_file": "docker-compose.yml",
            "file_tree": ["leadops-ai/", "  backend/", "  frontend/", "  docker-compose.yml", "  .env"],
            "code_lines": [
                "services:",
                "  postgres:",
                "    image: postgres:16-alpine",
                "    ports: ['5432:5432']",
                "    environment: { POSTGRES_DB: leadops }",
                "  redis:",
                "    image: redis:7-alpine",
                "    ports: ['6379:6379']",
            ],
            "terminal_cmd": "docker compose up -d",
            "terminal_out": "✓ Container leadops-postgres-1 Healthy  |  leadops-redis-1 Healthy",
            "ui_mode": "docker_services",
            "ui_title": "DOCKER RUNTIME • INFRASTRUCTURE",
            "spoken": "Next step mein docker compose dot yml likh kar PostgreSQL 16 aur Redis 7 ko ek command se start karte hain. Dekho dono containers healthy status ke saath local ports par ready hain!",
        },
        {
            "chapter_title": "FastAPI Health Endpoint & Live Check",
            "active_file": "backend/app/main.py",
            "file_tree": ["backend/", "  app/", "    config.py", "    main.py", "  docker-compose.yml"],
            "code_lines": [
                "from fastapi import FastAPI",
                "from app.config import settings",
                "",
                "app = FastAPI(title='LeadOps AI')",
                "",
                "@app.get('/health')",
                "async def health():",
                "    return {'status': 'ok', 'env': 'prod'}",
            ],
            "terminal_cmd": "uvicorn app.main:app --reload --port 8000",
            "terminal_out": "INFO: Uvicorn running on http://127.0.0.1:8000  |  GET /health 200 OK",
            "ui_mode": "api_logs",
            "ui_title": "LIVE TELEMETRY • HTTP REQUEST LOGS",
            "spoken": "Ab app dot main dot py mein pehla health endpoint banate hain aur uvicorn run karte hain. Right side par live 200 OK telemetry dekh sakte ho — hamara base system bilkul ready hai!",
        },
        {
            "chapter_title": "Episode 2 Preview & Source Code CTA",
            "active_file": "backend/app/models/lead.py",
            "file_tree": ["leadops-ai/", "  backend/app/models/lead.py  (Next Ep)", "  docker-compose.yml", "  README.md"],
            "code_lines": [
                "# Coming in Episode 2 (Monday 10 AM):",
                "# 1. Async SQLAlchemy Lead & Tenant Models",
                "# 2. Alembic Database Migrations",
                "# 3. Indexed JSONB Payload Storage",
            ],
            "terminal_cmd": "git add . && git commit -m 'ep01: architecture & docker setup'",
            "terminal_out": "✓ [main] ep01: architecture & docker setup (ready for Ep 2)",
            "ui_mode": "outro",
            "ui_title": "EPISODE 02 • MONDAY 10:00 AM",
            "spoken": "Episode 1 ka poora setup aur Docker infrastructure ready hai! Monday subah 10 baje Episode 2 mein hum PostgreSQL tables aur Alembic migrations likhenge. Subscribe karo aur comment mein BUILD likho!",
        },
    ]


def plan_episode_scenes(ep_meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate structured, step-by-step developer scenes for the given episode."""
    if int(ep_meta.get("episode", 1)) == 1 and (is_demo_mode() or os.getenv("LONG_EP_USE_TEMPLATE_EP1", "1") == "1"):
        # Episode 1 has a battle-tested, 100% verified production setup walkthrough
        return _default_ep1_scenes()

    if not is_demo_mode():
        prompt = f"""You are a senior Principal Engineer creating Episode {ep_meta['episode']} of a real enterprise SaaS YouTube tutorial series.
Title: {ep_meta['title']}
Stack: {', '.join(ep_meta['stack'])}
Episode Goal: {ep_meta['goal']}

Return a JSON array of 7 to 9 sequential scenes. Each scene MUST teach one real step (folder setup, dependencies, config, actual code file, terminal command, live verification, or Episode {ep_meta['episode'] + 1} preview).
Every scene object MUST have:
- chapter_title (short 3-5 words)
- active_file (exact file path like backend/app/models/lead.py)
- file_tree (array of 5-7 short tree lines)
- code_lines (array of 4-8 real, valid code/config lines, max 54 chars each)
- terminal_cmd (1 real shell command)
- terminal_out (1 realistic output line starting with ✓ or INFO:)
- ui_mode (one of: architecture_flow, enterprise_table, terminal_checks, enterprise_form, docker_services, api_logs, outro)
- ui_title (uppercase short label)
- spoken (natural Hinglish explanation, 25-40 words, NO emojis)

Last scene ui_mode MUST be "outro". Return strict JSON array only."""
        try:
            res = call_llm_json(prompt, system_role="Output strict JSON array only. Real production code, no placeholders.")
            items = res if isinstance(res, list) else (res.get("scenes") if isinstance(res, dict) else [])
            valid = [s for s in (items or []) if isinstance(s, dict) and s.get("spoken") and s.get("code_lines")]
            if len(valid) >= 5:
                return valid
        except Exception:
            pass

    # Clean deterministic fallback scaled to the episode metadata
    ep_num = int(ep_meta.get("episode", 1))
    scenes = _default_ep1_scenes()
    scenes[0]["spoken"] = f"Aaj Episode {ep_num} mein hum {ep_meta['goal']} step-by-step build karenge. Left mein file structure aur code dekho!"
    scenes[-1]["spoken"] = f"Episode {ep_num} complete ho gaya! Next episode mein hum agla production module build karenge. Subscribe karo aur comment mein BUILD likho!"
    return scenes


def generate_episode_thumbnail(ep_meta: dict[str, Any], out_png: Path) -> Path:
    """Render a high-CTR 1280x720 dark-zinc YouTube Thumbnail with 3D Presenter Character."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (9, 9, 11))  # #09090b
    draw = ImageDraw.Draw(img)

    for x in range(0, W, 48):
        draw.line([(x, 0), (x, H)], fill=(24, 24, 27), width=1)
    for y in range(0, H, 48):
        draw.line([(0, y), (W, y)], fill=(24, 24, 27), width=1)

    def font(sz: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        candidates = (
            [r"C:\Windows\Fonts\arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", r"C:\Windows\Fonts\consolab.ttf"]
            if bold else
            [r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", r"C:\Windows\Fonts\consola.ttf"]
        )
        for p in candidates:
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    f_pill, f_h1, f_sub, f_code = font(22, True), font(54, True), font(25, False), font(20, False)

    # Top episode badge
    draw.rounded_rectangle([64, 58, 600, 108], radius=10, fill=(24, 24, 27), outline=(52, 211, 153), width=2)
    draw.text((84, 71), ep_meta["thumb_top"][:38], font=f_pill, fill=(52, 211, 153))

    # Main high-CTR hook titles
    draw.text((64, 148), ep_meta["thumb_h1"][:22], font=f_h1, fill=(250, 250, 250))
    draw.text((64, 222), ep_meta["thumb_h2"][:24], font=f_h1, fill=(52, 211, 153))
    draw.text((64, 314), "  |  ".join(ep_meta["stack"][:4]), font=f_sub, fill=(161, 161, 170))

    # Bottom mini code status strip on left
    draw.rounded_rectangle([64, 392, 680, 560], radius=14, fill=(17, 17, 19), outline=(39, 39, 42), width=2)
    draw.text((88, 412), f"FILE: {ep_meta['slug']}.py", font=f_pill, fill=(228, 228, 231))
    draw.text((88, 456), "[OK] Production Code + Live Architecture", font=f_code, fill=(52, 211, 153))
    draw.text((88, 496), "[OK] Step-by-Step Hinglish Walkthrough", font=f_code, fill=(212, 212, 216))

    # Right 3D Presenter Character studio card
    if PRESENTER_IMG.exists():
        card_x0, card_y0, card_x1, card_y1 = 736, 56, 1216, 656
        draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=24, fill=(255, 255, 255), outline=(52, 211, 153), width=4)
        ch = Image.open(PRESENTER_IMG).convert("RGB").resize((460, 460), Image.Resampling.LANCZOS)
        img.paste(ch, (card_x0 + 10, card_y0 + 24))
        draw.rounded_rectangle([card_x0 + 28, card_y1 - 86, card_x1 - 28, card_y1 - 24], radius=12, fill=(9, 9, 11))
        draw.text((card_x0 + 72, card_y1 - 68), "FULL REAL-WORLD BUILD", font=f_pill, fill=(52, 211, 153))
    else:
        draw.rounded_rectangle([720, 96, 1216, 620], radius=16, fill=(24, 24, 27), outline=(39, 39, 42), width=2)
        draw.text((750, 128), f"{ep_meta['slug']}.py", font=f_pill, fill=(228, 228, 231))

    draw.text((64, 626), "@codewithpiyush.ai", font=f_sub, fill=(228, 228, 231))
    img.save(out_png)
    return out_png


def _render_enterprise_right_panel(sc: dict[str, Any]) -> str:
    """Render Shadcn/Linear/Vercel-style dark-zinc enterprise UI (no generic blue cards)."""
    mode = sc.get("ui_mode", "enterprise_table")
    title = html.escape(sc.get("ui_title") or "PRODUCTION SYSTEM")

    if mode == "architecture_flow":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">PRODUCTION</span></div>
        <div class="ent-stack">
          <div class="ent-node"><span class="n-lbl">CLIENT LAYER</span><span class="n-val">Next.js 15 App Router • TypeScript</span></div>
          <div class="ent-arrow">↓ HTTPS / WebSocket</div>
          <div class="ent-node"><span class="n-lbl">API GATEWAY</span><span class="n-val">FastAPI + Pydantic v2 Validation</span></div>
          <div class="ent-arrow">↓ Async Enqueue (&lt;40ms)</div>
          <div class="ent-row2">
            <div class="ent-node"><span class="n-lbl">QUEUE</span><span class="n-val">Redis 7</span></div>
            <div class="ent-node"><span class="n-lbl">PRIMARY DB</span><span class="n-val">PostgreSQL 16</span></div>
          </div>
        </div>"""

    if mode == "docker_services":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">2/2 HEALTHY</span></div>
        <div class="ent-table">
          <div class="t-row t-hdr"><span>SERVICE</span><span>IMAGE</span><span>PORT</span><span>STATUS</span></div>
          <div class="t-row"><span>postgres</span><span class="mono">postgres:16-alpine</span><span class="mono">5432</span><span class="ent-badge ok">● Healthy</span></div>
          <div class="t-row"><span>redis</span><span class="mono">redis:7-alpine</span><span class="mono">6379</span><span class="ent-badge ok">● Healthy</span></div>
          <div class="t-row"><span>network</span><span class="mono">leadops_default</span><span class="mono">bridge</span><span class="ent-badge">Active</span></div>
        </div>"""

    if mode == "api_logs":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">LISTENING :8000</span></div>
        <div class="ent-table">
          <div class="t-row t-hdr"><span>METHOD</span><span>PATH</span><span>LATENCY</span><span>STATUS</span></div>
          <div class="t-row"><span class="mono">GET</span><span class="mono">/health</span><span class="mono">4ms</span><span class="ent-badge ok">200 OK</span></div>
          <div class="t-row"><span class="mono">GET</span><span class="mono">/docs</span><span class="mono">11ms</span><span class="ent-badge ok">200 OK</span></div>
          <div class="t-row"><span class="mono">POST</span><span class="mono">/api/v1/leads</span><span class="mono">36ms</span><span class="ent-badge ok">202 Accepted</span></div>
        </div>"""

    if mode == "enterprise_form":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">SCHEMA VALIDATED</span></div>
        <div class="ent-stack">
          <div class="ent-kv"><span class="k">DATABASE_URL</span><span class="v mono">postgresql+asyncpg://localhost:5432/leadops</span></div>
          <div class="ent-kv"><span class="k">REDIS_URL</span><span class="v mono">redis://localhost:6379/0</span></div>
          <div class="ent-kv"><span class="k">OPENAI_API_KEY</span><span class="v mono">sk-proj-••••••••••••49a2</span></div>
          <div class="ent-kv"><span class="k">CONFIG_GUARD</span><span class="v ok">✓ Fail-Fast Startup Check Active</span></div>
        </div>"""

    if mode == "terminal_checks":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">LOCKED VERSIONS</span></div>
        <div class="ent-table">
          <div class="t-row t-hdr"><span>PACKAGE</span><span>VERSION</span><span>ROLE</span><span>STATE</span></div>
          <div class="t-row"><span class="mono">fastapi</span><span class="mono">0.115.6</span><span>Async API</span><span class="ent-badge ok">Installed</span></div>
          <div class="t-row"><span class="mono">sqlalchemy</span><span class="mono">2.0.36</span><span>Async ORM</span><span class="ent-badge ok">Installed</span></div>
          <div class="t-row"><span class="mono">redis</span><span class="mono">5.2.1</span><span>Job Broker</span><span class="ent-badge ok">Installed</span></div>
        </div>"""

    if mode == "outro":
        return f"""
        <div class="ent-head"><span>{title}</span><span class="ent-badge ok">SERIES ACTIVE</span></div>
        <div style="margin:26px 0 18px;font-size:38px;font-weight:800;color:#fafafa;">Next: Database Models &amp; Migrations</div>
        <div style="font-size:22px;color:#a1a1aa;line-height:1.5;margin-bottom:26px;">Mon • Wed • Fri • Sun at 10:00 AM IST<br/>Comment <strong style="color:#fafafa;">"BUILD"</strong> for GitHub Repo &amp; Architecture</div>
        <div class="ent-cta">Subscribe @codewithpiyush.ai</div>"""

    # Default: enterprise_table
    return f"""
    <div class="ent-head"><span>{title}</span><span class="ent-badge ok">MODULAR LAYER</span></div>
    <div class="ent-table">
      <div class="t-row t-hdr"><span>DIRECTORY</span><span>PURPOSE</span><span>ISOLATION</span><span>READY</span></div>
      <div class="t-row"><span class="mono">app/api/</span><span>HTTP Routes</span><span>Async</span><span class="ent-badge ok">✓</span></div>
      <div class="t-row"><span class="mono">app/models/</span><span>DB Tables</span><span>ORM</span><span class="ent-badge ok">✓</span></div>
      <div class="t-row"><span class="mono">app/workers/</span><span>AI Queue Jobs</span><span>Decoupled</span><span class="ent-badge ok">✓</span></div>
    </div>"""


def _render_long_talking_presenter_mp4(
    img_path: Path,
    beats: list[dict[str, Any]],
    proj_dir: Path,
    total_dur: float,
    out_mp4: Path,
) -> bool:
    """Render an audio-synced 480x480 talking 3D presenter video for the 16:9 PiP card."""
    if not img_path.exists():
        return False
    try:
        import cv2
        import numpy as np
    except Exception:
        return False

    fps = 30
    total_frames = max(1, int(round(total_dur * fps)))
    src = cv2.imread(str(img_path))
    if src is None:
        return False
    # Base image is 1024x1024; resize to 512x512 for fast encoding (coords scale by 0.5)
    base = cv2.resize(src, (512, 512), interpolation=cv2.INTER_AREA)
    h, w = base.shape[:2]
    mx, my, rx, ry = 259, 174, 21, 7
    eyes = [(238, 130), (281, 133)]

    amp = np.zeros(total_frames, dtype=np.float32)
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    for b in beats:
        mp3_p = proj_dir / str(b["file"])
        if not mp3_p.exists():
            continue
        raw = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(mp3_p), "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"],
            capture_output=True, check=True,
        ).stdout
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        step = 16000 // fps
        n_b = max(1, len(samples) // step)
        rms_b = [float(np.sqrt(np.mean(samples[i * step:(i + 1) * step] ** 2))) for i in range(n_b)]
        peak = max(rms_b) if rms_b else 1.0
        f0 = int(round(float(b["absStart"]) * fps))
        for i, r in enumerate(rms_b):
            if 0 <= f0 + i < total_frames:
                amp[f0 + i] = min(1.0, max(0.0, (r / max(peak, 0.05) - 0.06) / 0.72))

    sm = np.zeros(total_frames, dtype=np.float32)
    cur = 0.0
    for f in range(total_frames):
        t = float(amp[f])
        cur = cur + (0.62 if t > cur else 0.42) * (t - cur)
        sm[f] = cur

    x0, x1 = max(0, mx - 75), min(w, mx + 75)
    y0, y1 = max(0, my - 80), min(h, my + 85)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)

    proc = subprocess.Popen(
        [
            ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "fast",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None

    for f in range(total_frames):
        o = float(sm[f])
        frame = base.copy()
        jaw_dy = (o * 9.0) if o > 0.06 else -1.5
        dx_w = (xx - mx) / float(rx * 1.45)
        dy_w = (yy - (my + 6)) / 18.0
        jaw_mask = np.exp(-(dx_w ** 2 + dy_w ** 2))
        below = np.clip((yy - (my - 2)) / 9.0, 0.0, 1.0)
        map_y = yy - jaw_dy * jaw_mask * below
        roi_warped = cv2.remap(base, xx, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        if o > 0.12:
            open_ry = max(1.8, ry * (0.25 + 0.95 * o))
            open_rx = rx * 0.82
            cy = my + 2 + o * 2.5
            cavity = (((xx - mx) / open_rx) ** 2 + ((yy - cy) / open_ry) ** 2)
            cav_alpha = np.clip((1.0 - cavity) * 1.8, 0.0, 1.0) * min(0.85, o * 0.92)
            dark = np.array([26, 20, 44], dtype=np.float32)
            roi_f = roi_warped.astype(np.float32)
            for c in range(3):
                roi_f[:, :, c] = roi_f[:, :, c] * (1.0 - cav_alpha) + dark[c] * cav_alpha
            roi_warped = np.clip(roi_f, 0, 255).astype(np.uint8)
        frame[y0:y1, x0:x1] = roi_warped

        bm = f % 92
        blink = {0: 0.45, 1: 1.0, 2: 0.65, 3: 0.2}.get(bm, 0.0)
        if blink > 0.0:
            for ex, ey in eyes:
                ex0, ex1 = max(0, ex - 15), min(w, ex + 15)
                ey0, ey1 = max(0, ey - 12), min(h, ey + 12)
                eyy, exx = np.mgrid[ey0:ey1, ex0:ex1].astype(np.float32)
                emask = np.exp(-(((exx - ex) / 11.0) ** 2 + ((eyy - ey) / 7.0) ** 2))
                emap_y = eyy - (8.0 * blink) * emask * np.clip((eyy - (ey - 8)) / 9.0, 0.0, 1.0)
                frame[ey0:ey1, ex0:ex1] = cv2.remap(frame, exx, emap_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        angle = np.sin(f * 0.11) * 0.7 + o * 1.0
        scale = 1.0 + o * 0.012
        M = cv2.getRotationMatrix2D((w * 0.5, h * 0.65), angle, scale)
        frame = cv2.warpAffine(frame, M, (w, h), borderValue=(255, 255, 255))
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    proc.wait()
    return proc.returncode == 0 and out_mp4.exists()


def render_long_episode_mp4(ep_meta: dict[str, Any], scenes: list[dict[str, Any]], out_mp4: Path) -> dict[str, Any]:
    """Render a 1920x1080 16:9 Enterprise Episode MP4 via HyperFrames with Rian voice + chapters."""
    if not is_hyperframes_available():
        raise RuntimeError("HyperFrames CLI or FFmpeg is not available.")

    ep_num = int(ep_meta["episode"])
    proj_dir = OUTPUT_DIR / f"_hf_long_ep_{ep_num:03d}"
    proj_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = proj_dir / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "hyperframes.json").write_text(
        json.dumps({"paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}, "media": {"autoProxy": True}, "authoringSkill": "hyperframes"}, indent=2),
        encoding="utf-8",
    )

    vo = asyncio.run(_synth_beats_audio(scenes, audio_dir))
    beats = vo["beats"]
    total_dur = float(vo["totalDuration"])

    presenter_mp4 = proj_dir / "assets" / "presenter.mp4"
    has_presenter_vid = _render_long_talking_presenter_mp4(PRESENTER_IMG, beats, proj_dir, total_dur, presenter_mp4)
    presenter_html = ""
    if has_presenter_vid:
        presenter_html = f'<div class="presenter-pip"><video class="clip" src="assets/presenter.mp4" data-start="0" data-duration="{total_dur:.2f}" muted playsinline></video><div class="pip-tag">AI MENTOR</div></div>'

    bgm_src, bgm_dur = ensure_sound_library()["tech_ambient_35s"]
    bgm_dest = audio_dir / bgm_src.name
    if not bgm_dest.exists():
        shutil.copyfile(bgm_src, bgm_dest)

    audio_tags: list[str] = []
    t_bgm = 0.0
    bi = 0
    while t_bgm < total_dur - 0.5:
        seg = min(bgm_dur, total_dur - t_bgm)
        audio_tags.append(f'<audio id="bgm-{bi}" class="clip" src="assets/audio/{bgm_src.name}" data-start="{t_bgm:.2f}" data-duration="{seg:.2f}"></audio>')
        t_bgm += bgm_dur
        bi += 1

    chapters: list[dict[str, Any]] = []
    beat_htmls: list[str] = []
    tweens: list[str] = [f'tl.to("#prog-fill", {{ scaleX: 1, duration: {total_dur:.2f}, ease: "none" }}, 0);']
    cap_divs: list[str] = []
    cap_id = 0

    for idx, (sc, b) in enumerate(zip(scenes, beats)):
        st = float(b["absStart"])
        mm, ss = int(st // 60), int(st % 60)
        chapters.append({"timestamp": f"{mm:02d}:{ss:02d}", "title": sc.get("chapter_title") or f"Step {idx + 1}"})
        audio_tags.append(f'<audio id="vo-{idx}" class="clip" src="{b["file"]}" data-start="{st:.3f}" data-duration="{b["duration"]:.3f}"></audio>')

        active_name = Path(str(sc.get("active_file") or "main.py")).name
        tree_html = "".join(
            f'<div class="ft-item {"active" if active_name in ln else ""}">{html.escape(ln)}</div>'
            for ln in (sc.get("file_tree") or ["leadops-ai/", "  main.py"])[:8]
        )
        code_html = "".join(
            f'<div id="cl-{idx}-{li}" class="c-line"><span class="ln">{li+1}</span>{html.escape(str(ln)[:58])}</div>'
            for li, ln in enumerate((sc.get("code_lines") or [])[:9])
        )
        right_html = _render_enterprise_right_panel(sc)

        beat_htmls.append(f"""
        <div id="scene-{idx}" class="scene">
          <div class="sc-header">
            <span class="sc-step">STEP {idx + 1:02d}/{len(scenes):02d}</span>
            <span class="sc-title">{html.escape(sc.get("chapter_title") or "")}</span>
          </div>
          <div class="workspace">
            <div class="pane explorer">
              <div class="pane-hdr">EXPLORER</div>
              {tree_html}
            </div>
            <div class="pane editor">
              <div class="pane-hdr"><span>{html.escape(str(sc.get("active_file") or "main.py"))}</span><span class="mono" style="color:#71717a;">UTF-8</span></div>
              <div class="code-body">{code_html}</div>
              <div id="tm-{idx}" class="term">
                <div class="term-cmd">❯ {html.escape(str(sc.get("terminal_cmd") or ""))}</div>
                <div class="term-out">{html.escape(str(sc.get("terminal_out") or ""))}</div>
              </div>
            </div>
            <div class="pane preview">{right_html}</div>
          </div>
        </div>""")

        if idx > 0:
            tweens.append(f'tl.to("#scene-{idx-1}", {{ opacity: 0, duration: 0.22 }}, {st:.2f});')
        tweens.append(f'tl.fromTo("#scene-{idx}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.30 }}, {st:.2f});')
        for li in range(len((sc.get("code_lines") or [])[:9])):
            tweens.append(f'tl.fromTo("#cl-{idx}-{li}", {{ opacity: 0, x: -12 }}, {{ opacity: 1, x: 0, duration: 0.22 }}, {st + 0.30 + li * 0.48:.2f});')
        tweens.append(f'tl.fromTo("#tm-{idx}", {{ opacity: 0, y: 8 }}, {{ opacity: 1, y: 0, duration: 0.28 }}, {st + max(1.8, float(b["duration"]) * 0.52):.2f});')

        words = b.get("words") or []
        for wi in range(0, len(words), 6):
            chunk = words[wi : wi + 6]
            cs = float(chunk[0]["absStart"])
            ce = max(cs + 0.35, float(chunk[-1]["absEnd"]) + 0.08)
            txt = " ".join(html.escape(w["text"]) for w in chunk)
            cap_divs.append(f'<div id="cg-{cap_id}" class="cap">{txt}</div>')
            tweens.append(f'tl.set("#cg-{cap_id}", {{ display: "block" }}, {cs:.3f});')
            tweens.append(f'tl.set("#cg-{cap_id}", {{ display: "none" }}, {ce:.3f});')
            cap_id += 1

    html_doc = f"""<!doctype html>
<html>
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1920, height=1080" />
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: 1920px; height: 1080px; overflow: hidden; background: #09090b; color: #fafafa; font-family: Inter, -apple-system, Arial, sans-serif; }}
    .mono {{ font-family: Consolas, "JetBrains Mono", monospace; }}
    #stage {{ position: relative; width: 1920px; height: 1080px; background: #09090b; }}
    .grid-bg {{ position: absolute; inset: 0; background-image: linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px); background-size: 48px 48px; }}
    .topbar {{ position: absolute; top: 28px; left: 56px; right: 56px; display: flex; justify-content: space-between; align-items: center; z-index: 20; }}
    .ep-pill {{ background: #18181b; border: 1px solid #3f3f46; color: #e4e4e7; font-weight: 800; font-size: 19px; padding: 8px 18px; border-radius: 8px; }}
    .prog-track {{ flex: 1; height: 4px; background: #27272a; margin: 0 28px; border-radius: 999px; overflow: hidden; }}
    #prog-fill {{ width: 100%; height: 100%; background: #fafafa; transform-origin: left center; transform: scaleX(0); }}
    .brand-pill {{ background: #fafafa; color: #09090b; font-weight: 900; font-size: 19px; padding: 8px 18px; border-radius: 8px; }}
    .scene {{ position: absolute; inset: 92px 56px 128px 56px; opacity: 0; display: flex; flex-direction: column; gap: 16px; }}
    .sc-header {{ display: flex; align-items: center; gap: 14px; }}
    .sc-step {{ font-family: Consolas, monospace; font-size: 17px; font-weight: 800; color: #34d399; background: rgba(16,185,129,0.12); border: 1px solid rgba(16,185,129,0.3); padding: 5px 12px; border-radius: 6px; }}
    .sc-title {{ font-size: 34px; font-weight: 800; color: #fafafa; letter-spacing: -0.02em; }}
    .workspace {{ flex: 1; display: grid; grid-template-columns: 270px 1.05fr 0.95fr; gap: 20px; min-height: 0; }}
    .pane {{ background: #111113; border: 1px solid #27272a; border-radius: 12px; padding: 20px; display: flex; flex-direction: column; overflow: hidden; }}
    .pane-hdr {{ display: flex; justify-content: space-between; font-size: 14px; font-weight: 800; color: #a1a1aa; letter-spacing: 0.06em; padding-bottom: 12px; margin-bottom: 14px; border-bottom: 1px solid #27272a; }}
    .ft-item {{ font-family: Consolas, monospace; font-size: 16px; color: #a1a1aa; padding: 6px 8px; border-radius: 6px; white-space: pre; }}
    .ft-item.active {{ background: #27272a; color: #fafafa; font-weight: 700; }}
    .code-body {{ flex: 1; font-family: Consolas, monospace; font-size: 21px; line-height: 1.72; color: #e4e4e7; }}
    .ln {{ color: #52525b; margin-right: 14px; user-select: none; }}
    .term {{ background: #09090b; border: 1px solid #27272a; border-radius: 8px; padding: 14px 16px; font-family: Consolas, monospace; font-size: 17px; }}
    .term-cmd {{ color: #e4e4e7; margin-bottom: 4px; }}
    .term-out {{ color: #34d399; font-weight: 700; }}
    .ent-head {{ display: flex; justify-content: space-between; align-items: center; font-size: 15px; font-weight: 800; color: #a1a1aa; padding-bottom: 12px; margin-bottom: 16px; border-bottom: 1px solid #27272a; }}
    .ent-badge {{ font-family: Consolas, monospace; font-size: 13px; font-weight: 800; padding: 4px 10px; border-radius: 6px; background: #27272a; color: #e4e4e7; }}
    .ent-badge.ok {{ background: rgba(16,185,129,0.14); color: #34d399; border: 1px solid rgba(16,185,129,0.3); }}
    .ent-stack {{ display: flex; flex-direction: column; gap: 12px; }}
    .ent-node {{ background: #18181b; border: 1px solid #27272a; border-radius: 10px; padding: 16px; display: flex; flex-direction: column; gap: 4px; }}
    .n-lbl {{ font-size: 13px; font-weight: 800; color: #71717a; }}
    .n-val {{ font-size: 20px; font-weight: 700; color: #fafafa; }}
    .ent-arrow {{ text-align: center; font-family: Consolas, monospace; font-size: 15px; color: #71717a; }}
    .ent-row2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
    .ent-table {{ display: flex; flex-direction: column; gap: 10px; }}
    .t-row {{ display: grid; grid-template-columns: 1.1fr 1.3fr 0.8fr 0.9fr; align-items: center; background: #18181b; border: 1px solid #27272a; border-radius: 8px; padding: 14px 14px; font-size: 17px; }}
    .t-hdr {{ background: transparent; border: none; font-size: 13px; font-weight: 800; color: #71717a; padding: 0 14px; }}
    .ent-kv {{ background: #18181b; border: 1px solid #27272a; border-radius: 8px; padding: 14px 16px; display: flex; justify-content: space-between; align-items: center; font-size: 17px; }}
    .ent-kv .k {{ color: #a1a1aa; font-weight: 700; }}
    .ent-kv .v.ok {{ color: #34d399; font-weight: 800; }}
    .ent-cta {{ display: inline-block; background: #fafafa; color: #09090b; font-weight: 900; font-size: 22px; padding: 14px 26px; border-radius: 10px; }}
    .cap-wrap {{ position: absolute; bottom: 30px; left: 100px; right: 320px; display: flex; justify-content: center; z-index: 30; }}
    .cap {{ display: none; background: rgba(9,9,11,0.94); border: 1px solid #3f3f46; color: #fafafa; font-size: 30px; font-weight: 700; padding: 12px 26px; border-radius: 10px; text-align: center; }}
    .presenter-pip {{ position: absolute; bottom: 34px; right: 44px; width: 224px; height: 224px; border-radius: 24px; overflow: hidden; background: #ffffff; border: 3px solid #34d399; box-shadow: 0 20px 50px rgba(0,0,0,0.65); z-index: 35; }}
    .presenter-pip video {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .pip-tag {{ position: absolute; bottom: 8px; left: 50%; transform: translateX(-50%); background: rgba(9,9,11,0.88); color: #34d399; font-family: Consolas, monospace; font-size: 12px; font-weight: 900; padding: 3px 10px; border-radius: 999px; border: 1px solid #34d399; }}
  </style>
</head>
<body>
  <div id="stage" data-composition-id="main" data-width="1920" data-height="1080" data-fps="30" data-duration="{total_dur:.2f}">
    <div class="grid-bg"></div>
    <div class="topbar">
      <div class="ep-pill">EPISODE {ep_num:02d} • LEADOPS AI</div>
      <div class="prog-track"><div id="prog-fill"></div></div>
      <div class="brand-pill">@codewithpiyush.ai</div>
    </div>
    {"".join(beat_htmls)}
    <div class="cap-wrap">{"".join(cap_divs)}</div>
    {presenter_html}
    {"".join(audio_tags)}
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    {chr(10).join("    " + tw for tw in tweens)}
    window.__timelines["main"] = tl;
    tl.seek(0);
  </script>
</body>
</html>"""

    (proj_dir / "index.html").write_text(html_doc, encoding="utf-8")
    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.unlink(missing_ok=True)

    ren = _run_hf(["render", "--quality", "draft", "-o", str(out_mp4)], cwd=proj_dir, timeout=420)
    if ren.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"HyperFrames 16:9 render failed (rc={ren.returncode}): {(ren.stderr or '')[-400:]}")

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    mastered = out_mp4.with_suffix(".master.mp4")
    m_proc = subprocess.run(
        [ffmpeg, "-y", "-i", str(out_mp4), "-c:v", "copy", "-af", "acompressor=threshold=-16dB:ratio=3:attack=5:release=50,loudnorm=I=-14:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(mastered)],
        capture_output=True, text=True, timeout=60,
    )
    if m_proc.returncode == 0 and mastered.exists() and mastered.stat().st_size > 10_000:
        mastered.replace(out_mp4)

    return {"mp4": str(out_mp4), "duration": total_dur, "chapters": chapters}


def _research_next_trending_series(completed_series: list[str]) -> tuple[str, list[dict[str, Any]]]:
    """Use live trend research + LLM to plan the next trending multi-episode enterprise project."""
    signals_txt = ""
    try:
        from src.agents.researcher import fetch_live_signals

        sigs = fetch_live_signals() or []
        signals_txt = "\n".join(f"- {s.topic} ({s.source})" for s in sigs[:8])
    except Exception:
        pass

    avoid = ", ".join(completed_series) if completed_series else "None"
    if not is_demo_mode():
        prompt = f"""You are a Principal Engineer & YouTube Tech Strategist for @codewithpiyush.ai.
The previous project series ({avoid}) has finished.
Research and pick ONE brand-new, high-demand, trending enterprise software/AI project for 2026-2027 based on these live market signals:
{signals_txt or "- AI Agents, RAG, Voice AI, Multi-Tenant SaaS, Real-Time Analytics, DevOps Automation"}

Return a strict JSON object with:
{{
  "series_name": "Short Project Name",
  "episodes": [
    {{
      "episode": 1,
      "slug": "ep01_short_slug",
      "title": "Build <Project> (Ep 1): <Real Setup/Module Title>",
      "thumb_top": "EPISODE 01  •  <SHORT SERIES TAG>",
      "thumb_h1": "2-3 WORD HOOK",
      "thumb_h2": "2-3 WORD TECH",
      "stack": ["Tech1", "Tech2", "Tech3", "Tech4"],
      "goal": "Exact real-world engineering goal of this episode."
    }}
  ]
}}
Include 6 sequential episodes from architecture & setup through database, backend, AI/core, frontend, and production deployment."""
        try:
            res = call_llm_json(prompt, system_role="Output strict JSON object only.")
            eps = res.get("episodes") if isinstance(res, dict) else None
            if isinstance(eps, list) and len(eps) >= 4 and res.get("series_name"):
                return str(res["series_name"]), eps
        except Exception:
            pass

    fallback_name = "AI Voice & RAG Support Platform"
    fallback_eps = [
        {
            "episode": i + 1,
            "slug": f"ep{i+1:02d}_voice_rag",
            "title": f"Build {fallback_name} (Ep {i+1}): {ttl}",
            "thumb_top": f"EPISODE {i+1:02d}  •  AI VOICE & RAG",
            "thumb_h1": h1,
            "thumb_h2": h2,
            "stack": ["Python", "FastAPI", "pgvector", "Next.js 15"],
            "goal": goal,
        }
        for i, (ttl, h1, h2, goal) in enumerate([
            ("Architecture, Folder Setup & pgvector Docker", "VOICE + RAG SETUP", "pgvector + Docker", "Set up monorepo, Python env, and pgvector + Redis containers."),
            ("Document Ingestion, Chunking & Embeddings", "VECTOR PIPELINE", "Embeddings + SQL", "Build async ingestion pipeline storing chunks in pgvector."),
            ("Streaming RAG API & Citation Guardrails", "STREAMING RAG API", "FastAPI + SSE", "Create streaming FastAPI endpoints with grounded citations."),
            ("Real-Time Voice Agent & WebRTC/WebSocket", "REALTIME VOICE AI", "WebSockets + Audio", "Connect real-time audio streaming with low-latency responses."),
            ("Next.js 15 Support Console & Live Transcripts", "SUPPORT CONSOLE", "Next.js 15 UI", "Build the enterprise agent dashboard in Next.js 15."),
            ("Docker Production Build, Eval & Cloud Deploy", "SHIP TO CLOUD", "Eval + Deploy", "Add RAG evaluation checks, Dockerfiles, and CI/CD deployment."),
        ])
    ]
    return fallback_name, fallback_eps


def run_and_publish_next_long_episode(publish: bool = True) -> dict[str, Any]:
    """Generate the next 16:9 Episode + 1280x720 Thumbnail, and optionally upload to YouTube."""
    state = load_series_state()
    curriculum = state.get("curriculum") or SERIES_CURRICULUM
    ep_num = int(state.get("next_episode", 1))

    if ep_num > len(curriculum):
        completed = list(state.get("completed_series") or [])
        if state.get("series_name"):
            completed.append(state["series_name"])
        new_name, new_curriculum = _research_next_trending_series(completed)
        state["completed_series"] = completed
        state["series_name"] = new_name
        state["curriculum"] = new_curriculum
        state["next_episode"] = 1
        ep_num = 1
        curriculum = new_curriculum
        save_series_state(state)

    ep_meta = next((c for c in curriculum if int(c.get("episode", 0)) == ep_num), curriculum[0])
    global_idx = len(state.get("published") or []) + 1

    LONG_EP_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = LONG_EP_DIR / f"ep_{global_idx:03d}.mp4"
    out_thumb = LONG_EP_DIR / f"ep_{global_idx:03d}_thumb.png"

    scenes = plan_episode_scenes(ep_meta)
    generate_episode_thumbnail(ep_meta, out_thumb)
    render_info = render_long_episode_mp4(ep_meta, scenes, out_mp4)

    chapter_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in render_info["chapters"])
    description = (
        f"{ep_meta['goal']}\n\n"
        f"Stack: {', '.join(ep_meta['stack'])}\n\n"
        f"Chapters:\n{chapter_lines}\n\n"
        f"Comment \"BUILD\" for the complete GitHub repository & architecture guide!\n"
        f"Follow on Instagram: @codewithpiyush.ai\n\n"
        f"#python #fastapi #nextjs #postgresql #redis #aiagents #saas #coding #codewithpiyush"
    )

    yt_res: dict[str, Any] = {"skipped": True}
    if publish:
        from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video

        if is_youtube_configured():
            yt_res = upload_youtube_video(
                out_mp4,
                title=ep_meta["title"][:95],
                description=description,
                tags=[*ep_meta["stack"], "Python", "AI", "SaaS", "Coding", "Tutorial"],
                is_short=False,
                thumbnail_path=out_thumb,
            )
            if yt_res.get("ok"):
                state["next_episode"] = ep_num + 1
                state.setdefault("published", []).append({
                    "episode": ep_num,
                    "title": ep_meta["title"],
                    "youtube_id": yt_res.get("youtube_id"),
                    "url": yt_res.get("url"),
                    "thumbnail_set": yt_res.get("thumbnail_set"),
                    "published_at": datetime.now().isoformat(),
                })
                save_series_state(state)
        else:
            yt_res = {"ok": False, "error": "YouTube credentials not configured."}

    return {
        "episode": ep_num,
        "title": ep_meta["title"],
        "mp4": str(out_mp4),
        "thumbnail": str(out_thumb),
        "duration": render_info["duration"],
        "chapters": render_info["chapters"],
        "youtube": yt_res,
    }
