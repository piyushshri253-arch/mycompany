"""CLI for Social Media Agent Force (signals, run, approve, status)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from src.agents.ab_tester import generate_ab_variants
from src.agents.algo_strategist import compute_algo_strategy, sync_windows_schedule
from src.agents.deconstructor import deconstruct_viral_reel
from src.agents.harness_audit import run_harness_audit
from src.agents.lead_responder import generate_lead_reply, generate_sales_pitch
from src.agents.meeting_room import ask_agent_in_meeting
from src.agents.researcher import fetch_live_signals, run_deep_research
from src.agents.style_cloner import clone_creator_style
from src.config import APPROVED_DIR, GEMINI_MODEL, PENDING_DIR, REJECTED_DIR
from src.dashboard import serve_dashboard
from src.integrations.instagram_api import auto_reply_dms, auto_reply_to_leads, discover_instagram_accounts
from src.llm import is_demo_mode
from src.pipeline import load_state, render_reel_markdown, run_pipeline, save_state

console = Console()


def cmd_signals() -> None:
    """Display live Tech/AI signals from Hacker News and Reddit."""
    with console.status("[bold cyan]Fetching live Tech/AI signals..."):
        signals = fetch_live_signals()

    table = Table(title="LIVE SIGNALS • TECH / AI / CODING")
    table.add_column("#", style="dim", width=3)
    table.add_column("Source", style="cyan", width=14)
    table.add_column("Title", style="white")
    table.add_column("Score", justify="right", style="green")
    table.add_column("Comments", justify="right", style="yellow")

    for idx, sig in enumerate(signals, start=1):
        table.add_row(str(idx), sig.source, sig.title[:80], str(sig.score), str(sig.comments))
    console.print(table)


def cmd_run(count: int, topic: str | None, with_image: bool, with_video: bool, with_mp4: bool, auto_approve: bool, language: str = "auto") -> None:
    """Run the multi-agent pipeline to generate pending or auto-approved Instagram Reels."""
    mode_label = "[yellow]DEMO MODE (no GEMINI_API_KEY set)[/yellow]" if is_demo_mode() else f"[green]GEMINI LIVE ({GEMINI_MODEL})[/green]"
    console.print(Panel(f"Starting Social Media Agent Force • {mode_label}", border_style="cyan"))

    reels = run_pipeline(
        count=count,
        topic_override=topic,
        with_image=with_image,
        with_video=with_video,
        with_mp4=with_mp4,
        auto_approve=auto_approve,
        language=language,
        on_step=lambda msg: console.print(f"  [cyan]>[/cyan] {msg}"),
    )

    for reel in reels:
        rid = reel["id"]
        script = reel["script"]
        review = reel["review"]
        console.print(
            Panel(
                f"[bold]{script['title']}[/bold]\n"
                f"Hook: [italic]{script['hook']}[/italic]\n"
                f"Guardrail Score: [bold]{review['score']}/10[/bold] | Saved to: [dim]output/pending/reel_{rid:03d}.md[/dim]",
                title=f"Reel #{rid:03d} Ready for Approval",
                border_style="green" if review["passed"] else "yellow",
            )
        )
    console.print("\nRun [bold cyan]python -m src.cli approve[/bold cyan] to review & approve.")


def _move_reel(json_path: Path, target_dir: Path, new_status: str, edited_hook: str | None = None) -> None:
    """Update status, optionally update hook, and move .json + .md to target_dir."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    data["status"] = new_status
    if edited_hook:
        data["script"]["hook"] = edited_hook
        if data["script"].get("scenes"):
            data["script"]["scenes"][0]["spoken"] = edited_hook

    md_path = json_path.with_suffix(".md")
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(render_reel_markdown(data), encoding="utf-8")

    shutil.move(str(json_path), str(target_dir / json_path.name))
    if md_path.exists():
        shutil.move(str(md_path), str(target_dir / md_path.name))


def cmd_approve() -> None:
    """Interactive human-in-the-loop approval for pending Reels."""
    pending_files = sorted(PENDING_DIR.glob("reel_*.json"))
    if not pending_files:
        console.print("[yellow]Koi pending reel nahi hai. Pehle `python -m src.cli run` chalayein.[/yellow]")
        return

    state = load_state()
    for json_path in pending_files:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        script = data["script"]
        review = data["review"]

        body = (
            f"[bold cyan]Title:[/bold cyan] {script['title']}\n"
            f"[bold cyan]Hook (0-3s):[/bold cyan] {script['hook']}\n\n"
            f"[bold cyan]Scenes:[/bold cyan]\n"
            + "\n".join(f"  [{s['time']}] {s['spoken']}" for s in script.get("scenes", []))
            + f"\n\n[bold cyan]Caption:[/bold cyan]\n{script.get('caption', '')}\n"
            + f"\n[bold cyan]Guardrail:[/bold cyan] {review['score']}/10 — {review.get('reviewer_notes', '')}"
        )
        console.print(Panel(body, title=f"Reel #{data['id']:03d} is ready", border_style="magenta"))

        choice = Prompt.ask("Action", choices=["a", "e", "r", "s"], default="a")
        if choice == "a":
            _move_reel(json_path, APPROVED_DIR, "approved")
            state["approved"] += 1
            console.print(f"[green]Approved! Moved to output/approved/{json_path.stem}.md[/green]")
        elif choice == "e":
            new_hook = Prompt.ask("Enter updated Hook (0-3s)", default=script["hook"])
            _move_reel(json_path, APPROVED_DIR, "approved", edited_hook=new_hook)
            state["approved"] += 1
            console.print(f"[green]Edited & Approved! Moved to output/approved/{json_path.stem}.md[/green]")
        elif choice == "r":
            _move_reel(json_path, REJECTED_DIR, "rejected")
            state["rejected"] += 1
            console.print(f"[red]Rejected. Moved to output/rejected/{json_path.stem}.md[/red]")
        else:
            console.print("[dim]Skipped.[/dim]")
        save_state(state)


def cmd_status() -> None:
    """Show the $ social status --today style dashboard."""
    state = load_state()
    pending_count = len(list(PENDING_DIR.glob("reel_*.json")))
    approved_count = len(list(APPROVED_DIR.glob("reel_*.json")))
    rejected_count = len(list(REJECTED_DIR.glob("reel_*.json")))

    table = Table(title="$ social status --today")
    table.add_column("Metric", style="cyan")
    table.add_column("Count", justify="right", style="bold white")
    table.add_row("Scripts Written (Total)", str(state.get("scripts_written", 0)))
    table.add_row("Pending Approval", str(pending_count))
    table.add_row("Approved & Ready to Shoot", str(approved_count))
    table.add_row("Rejected", str(rejected_count))
    table.add_row("Mode", "DEMO (Offline)" if is_demo_mode() else f"Gemini ({GEMINI_MODEL})")
    table.add_row("Last Run", str(state.get("last_run") or "Never"))
    console.print(table)


def cmd_lead_reply(message: str, channel: str) -> None:
    """Generate a tailored DM/Comment reply for a prospective Web App client."""
    reply = generate_lead_reply(message, channel=channel)
    console.print(Panel(reply, title=f"Client {channel.upper()} Reply", border_style="green"))


def cmd_sales_pitch(target: str) -> None:
    """Generate a cold outreach DM pitch for a target business niche."""
    pitch = generate_sales_pitch(target)
    console.print(Panel(pitch, title=f"Sales Pitch ({target})", border_style="cyan"))


def cmd_ig_check() -> None:
    """Check Meta token in .env and list linked Instagram Business accounts."""
    try:
        pages = discover_instagram_accounts()
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        return

    if not pages:
        console.print("[yellow]Koi linked Facebook Page ya Instagram Business Account nahi mila. Token permissions check karein.[/yellow]")
        return

    table = Table(title="Linked Facebook Pages & Instagram Business Accounts")
    table.add_column("FB Page", style="cyan")
    table.add_column("IG Username", style="green")
    table.add_column("IG_USER_ID", style="bold white")
    for p in pages:
        ig = p.get("instagram_business_account") or {}
        table.add_row(p.get("name", ""), ig.get("username", "Not linked"), ig.get("id", "-"))
    console.print(table)


def main() -> None:
    parser = argparse.ArgumentParser(description="Social Media Agent Force CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("signals", help="Fetch and display live Tech/AI signals")

    run_p = sub.add_parser("run", help="Run the multi-agent pipeline")
    run_p.add_argument("--count", type=int, default=1, help="Number of reels to generate")
    run_p.add_argument("--topic", type=str, default=None, help="Optional custom topic")
    run_p.add_argument("--with-image", action="store_true", help="Generate 9:16 cover image")
    run_p.add_argument("--with-video", action="store_true", help="Generate 9:16 B-roll video clip")
    run_p.add_argument("--with-mp4", action="store_true", help="Render full 1080x1920 MP4 Reel")
    run_p.add_argument("--auto", action="store_true", help="Auto-approve if Guardrail passes (no manual prompt)")
    run_p.add_argument("--lang", choices=["auto", "hinglish", "hindi", "english"], default="auto")

    lead_p = sub.add_parser("lead-reply", help="Generate a client DM/comment reply")
    lead_p.add_argument("message", type=str, help="Incoming client comment or DM")
    lead_p.add_argument("--channel", choices=["dm", "comment"], default="dm")

    pitch_p = sub.add_parser("sales-pitch", help="Generate a cold outreach sales pitch")
    pitch_p.add_argument("target", type=str, help="Target business niche (e.g. Dental Clinic)")

    ui_p = sub.add_parser("ui", help="Launch the Web Dashboard UI")
    ui_p.add_argument("--port", type=int, default=8765, help="Port to serve dashboard on")

    sub.add_parser("approve", help="Review and approve/edit/reject pending reels")
    sub.add_parser("status", help="Show pipeline status dashboard")
    sub.add_parser("ig-check", help="Verify IG_ACCESS_TOKEN in .env and find IG_USER_ID")
    ar_p = sub.add_parser("auto-reply", help="Scan @piyushshri253 comments and auto-reply to leads")
    ar_p.add_argument("--live", action="store_true", help="Actually post replies (default is dry-run preview)")

    meet_p = sub.add_parser("meeting", help="Ask any agent for a live standup report")
    meet_p.add_argument("agent", type=str, help="Agent name (e.g. 'Chief of Staff', 'Script Writer')")
    meet_p.add_argument("question", type=str, nargs="?", default="Kya work chal raha hai aur aage ka schedule kya hai?")

    sub.add_parser("audit", help="Run ECC-style self-inspection & harness audit")
    ab_p = sub.add_parser("ab-test", help="Generate A/B test variants for a Reel")
    ab_p.add_argument("reel_id", type=int, help="Reel number (e.g. 4)")
    dr_p = sub.add_parser("research", help="Run Deep Researcher Agent across HN, Reddit & Dev.to")
    dr_p.add_argument("query", type=str, nargs="?", default="Web App Development & AI Automation for Businesses")

    pn_p = sub.add_parser("post-now", help="Instantly research, create & publish a Reel or Graphic to Instagram")
    pn_p.add_argument("--type", choices=["reel", "graphic"], default="reel", help="Publish MP4 Reel or Graphic Photo")
    pn_p.add_argument("--topic", type=str, default=None, help="Optional topic override")

    dec_p = sub.add_parser("deconstruct", help="Content-OS Desmontar: break a viral reel/topic into 5-card storyboard")
    dec_p.add_argument("text", type=str, help="Viral reel caption, transcript, or topic")

    algo_p = sub.add_parser("algo-plan", help="Let Algo Strategist decide today's Reels/Graphics count & times")
    algo_p.add_argument("--execute", action="store_true", help="Automatically create & publish today's decided posts")

    cs_p = sub.add_parser("clone-style", help="Download & clone a creator's editing style via yt-dlp")
    cs_p.add_argument("source", type=str, help="Reference Reel/Short URL or style description")

    args = parser.parse_args()
    if args.command == "signals":
        cmd_signals()
    elif args.command == "run":
        cmd_run(
            count=args.count,
            topic=args.topic,
            with_image=args.with_image,
            with_video=args.with_video,
            with_mp4=args.with_mp4,
            auto_approve=args.auto,
            language=args.lang,
        )
    elif args.command == "auto-reply":
        items = auto_reply_to_leads(dry_run=not args.live)
        dms = auto_reply_dms(dry_run=not args.live)
        console.print(f"[green]Processed {len(items)} comment(s) and {len(dms)} DM(s).[/green]")
        for it in items:
            console.print(Panel(f"@{it['username']}: {it['comment']}\n\nReply: {it['reply']}", title=it["status"].upper()))
    elif args.command == "meeting":
        res = ask_agent_in_meeting(args.agent, args.question)
        console.print(Panel(res["reply"], title=f"🎙️ Meeting Report: {args.agent}", border_style="magenta"))
    elif args.command == "audit":
        res = run_harness_audit()
        table = Table(title=f"🛡️ Harness Audit ({res['score']})")
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="bold")
        table.add_column("Detail", style="white")
        for c in res["checks"]:
            table.add_row(c["name"], "[green]PASS[/green]" if c["ok"] else "[yellow]WARN[/yellow]", c["detail"])
        console.print(table)
    elif args.command == "ab-test":
        res = generate_ab_variants(args.reel_id)
        for v in res.get("variants", []):
            console.print(Panel(f"Hook: {v['hook']}\nColor: {v['color_theme']}", title=v["name"], border_style="cyan"))
    elif args.command == "research":
        rep = run_deep_research(args.query)
        console.print(Panel(rep, title="🔍 Deep Researcher Report", border_style="cyan"))
    elif args.command == "post-now":
        cmd_run(
            count=1,
            topic=args.topic,
            with_image=(args.type == "graphic"),
            with_video=False,
            with_mp4=(args.type == "reel"),
            auto_approve=True,
        )
    elif args.command == "deconstruct":
        res = deconstruct_viral_reel(args.text)
        lines = [f"Hook: {res['extracted_hook']}", f"Why it works: {res['why_it_works']}", ""]
        for c in res.get("storyboard", []):
            lines.append(f"[{c['card']}] {c['text']} (Visual: {c['visual']})")
        console.print(Panel("\n".join(lines), title="🔬 Content-OS Desmontar (5-Card Storyboard)", border_style="magenta"))
    elif args.command == "algo-plan":
        plan = compute_algo_strategy()
        synced = sync_windows_schedule(plan)
        slot_lines = [
            f"• {s['time']} — [{s['type'].upper()}] {s['reason']}"
            for s in plan.get("slots", [])
        ]
        if synced:
            slot_lines.append("\nWindows Tasks Synced: " + ", ".join(synced))
        console.print(Panel(
            f"Reels Today: {plan.get('reels_per_day')} | Graphics Today: {plan.get('graphics_per_day')}\n"
            f"Notes: {plan.get('algo_notes')}\n\n" + "\n".join(slot_lines),
            title="📊 Instagram Algorithm Strategist Plan",
            border_style="green",
        ))
        if args.execute:
            if plan.get("reels_per_day", 0) > 0:
                cmd_run(count=int(plan["reels_per_day"]), topic=None, with_image=False, with_video=False, with_mp4=True, auto_approve=True, language="auto")
            if plan.get("graphics_per_day", 0) > 0:
                cmd_run(count=int(plan["graphics_per_day"]), topic=None, with_image=True, with_video=False, with_mp4=False, auto_approve=True, language="auto")
    elif args.command == "clone-style":
        st = clone_creator_style(args.source)
        console.print(Panel(f"Style: {st.get('style_name')}\nCut: {st.get('cut_seconds')}s | Words/Caption: {st.get('words_per_caption')}\nNotes: {st.get('notes')}", title="🎬 Editing Style Cloned & Saved", border_style="magenta"))
    elif args.command == "lead-reply":
        cmd_lead_reply(message=args.message, channel=args.channel)
    elif args.command == "sales-pitch":
        cmd_sales_pitch(target=args.target)
    elif args.command == "ui":
        serve_dashboard(port=args.port)
    elif args.command == "approve":
        cmd_approve()
    elif args.command == "status":
        cmd_status()
    elif args.command == "ig-check":
        cmd_ig_check()


if __name__ == "__main__":
    main()
