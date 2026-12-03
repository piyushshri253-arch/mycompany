# Social Media Agent Force (Instagram Reels — Tech / AI / Coding)

Aapka apna **Multi-Agent Social Media Automation System** — Research, Trends, Competitor Patterns, Hooks, Full Reel Scripts, Guardrails, aur Human Approval workflow ke saath (no auto-upload).

## Architecture (Agents)
1. **Live Signal Researcher (`researcher.py`)**: Hacker News & Reddit (`r/LocalLLaMA`, `r/artificial`, `r/MachineLearning`) se live trending Tech/AI topics fetch karta hai.
2. **Competitor & Pattern Analyst (`competitor_analyst.py`)**: `knowledge/rivals.md` aur `knowledge/formats.md` ke basis par best viral angle aur Reel format select karta hai.
3. **Hook Writer (`hook_writer.py`)**: 0-3 second ke 5 scroll-stopping Hinglish/English hooks banata hai aur best hook pick karta hai.
4. **Script Writer (`script_writer.py`)**: Poori 30-45s Instagram Reel script likhta hai (Hook, Body, Visual/B-roll cues, On-screen text, CTA, Caption, Hashtags).
5. **Guardrail Reviewer (`guardrail_reviewer.py`)**: `knowledge/rules.md` ke hisaab se risky claims check karta hai aur script ko score karta hai.
6. **Human Approval Flow (`cli.py approve`)**: Har generated reel ko aapke paas bhejta hai — **Approve / Edit / Reject** karne ke liye.

## Quick Start

```powershell
# 1. Virtual environment banayein aur activate karein
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Dependencies install karein
pip install -r requirements.txt

# 3. .env file set karein (Gemini API key daalein; bina key ke DEMO mode mein chalega)
copy .env.example .env
```

## Commands

```powershell
# Live Tech/AI signals dekhein
python -m src.cli signals

# Multi-agent pipeline chalayein (1 naya Reel script generate karein)
python -m src.cli run --count 1

# Pending reels ko Approve / Edit / Reject karein
python -m src.cli approve

# Aaj ka status dashboard dekhein
python -m src.cli status
```

## Customize Your Knowledge Base
`knowledge/` folder mein 9 files hain (`brand-voice.md`, `audience.md`, `hooks.md`, `rivals.md`, `formats.md`, `offers.md`, `rules.md`, `scripts.md`, `approvals.md`). Apne brand aur style ke hisaab se inhe edit karein!
