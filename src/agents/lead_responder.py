"""Agent 7: Client Lead DM & Comment Auto-Responder."""

from __future__ import annotations

from src.knowledge_loader import format_knowledge_context, load_knowledge_base
from src.llm import call_llm, is_demo_mode


def generate_lead_reply(
    client_message: str,
    channel: str = "dm",
    conversation_history: list[str] | None = None,
    sender_name: str = "",
) -> str:
    """Generate a context-aware, human-like Hinglish reply that reads the full chat and moves the lead forward."""
    if is_demo_mode():
        return (
            "Hey! Thanks for reaching out 🙌\n"
            "Main Piyush hoon — aap kis business/industry ke liye Web App ya automation dekh rahe hain?"
        )

    from src.agents.growth_intelligence import CLIENT_DISCOVERY_QUESTIONS

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "offers", "brand-voice"])
    hist_block = "\n".join(conversation_history or []) or f"Client: {client_message}"
    who = f" (@{sender_name})" if sender_name else ""
    disc_qs = "\n".join(f"   - {q}" for q in CLIENT_DISCOVERY_QUESTIONS)
    prompt = f"""{ctx}

FULL RECENT CONVERSATION{who} ON {channel.upper()}:
{hist_block}

LATEST CLIENT MESSAGE TO REPLY TO:
"{client_message}"

Think smartly like Piyush Srivastava himself chatting on Instagram DM. Do NOT send a robotic template or aggressive sales pitch!
Discovery Questions to weave in naturally when qualifying a business lead (pick 1-2 not yet answered):
{disc_qs}

Rules:
1. Read the FULL RECENT CONVERSATION carefully — NEVER repeat a question you already asked or that the client already answered.
2. LANGUAGE MATCH: If the user wrote in English, reply in crisp natural English. If they wrote in Hindi or Hinglish, reply in natural Hinglish. Keep it to 2-4 crisp lines.
3. Progress the conversation naturally:
   - If they just commented/said a keyword like "Hi" / "AUTOMATION" / "BUILD" / "CLASS" / "CODE" / "INTERVIEW" -> greet warmly, give a quick 1-line helpful hook/summary, and ask whether they want to learn/build it themselves or get it set up for their business.
   - If they shared their business/problem -> suggest 1 concrete custom software/AI workflow for their exact niche and offer a quick 15-min workflow audit.
   - If they asked about price, timeline, or next steps -> give a realistic range/timeline and invite them for a 15-min call on +91 9205876880 or piyushshri253@gmail.com.
4. Sound completely natural, helpful, and human."""
    return call_llm(prompt, system_role="You are Piyush closing a real Web App client over Instagram DM.")


def generate_short_comment_ack(comment_text: str, username: str = "") -> str:
    """Generate a short, natural 1-line public comment reply (no phone/email, points to DM)."""
    if is_demo_mode():
        return f"Thanks @{username}! 🙌 Check your DM — maine details share kar di hain 📩"

    prompt = f"""A user (@{username}) commented on Piyush's Instagram post:
"{comment_text}"

Write a VERY SHORT, natural, friendly 1-line public Instagram comment reply (max 12 words).
Rules:
- Acknowledge what they said naturally.
- Tell them to check their DM ("Check your DM 📩").
- NEVER include phone numbers, emails, or a long sales pitch in the public comment."""
    return call_llm(prompt, system_role="You are Piyush's Social Media Engagement Agent.")


def generate_sales_pitch(target_business: str) -> str:
    """Generate a personalized cold outreach DM/email pitch for a target business."""
    if is_demo_mode():
        return (
            f"Hi! Main Piyush hoon — hum {target_business} ke liye custom Web Apps aur automated booking/CRM dashboards banate hain.\n\n"
            f"Maine dekha ki kaafi {target_business} owners abhi bhi Excel aur manual WhatsApp par leads manage karte hain, jisse clients miss hote hain.\n"
            "Main aapke liye ek free 2-min custom Web App demo/mockup bana sakta hoon — kya main bhejun?\n"
            "Contact: piyushshri253@gmail.com | +91 9205876880"
        )

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "offers", "brand-voice"])
    prompt = f"""{ctx}

TARGET BUSINESS / NICHE TO PITCH:
"{target_business}"

Write a short, non-spammy, high-converting cold outreach DM (under 80 words) in natural Hinglish:
1. Call out a specific manual pain point for {target_business}.
2. Offer a free 2-min custom Web App prototype/audit (no hard sell).
3. End with a soft question + Piyush's contact (piyushshri253@gmail.com / 9205876880)."""
    return call_llm(prompt, system_role="You are Piyush's Outbound Sales Pitch Agent.")


def generate_pro_english_outreach(
    username: str,
    bio: str = "",
    reel_caption: str = "",
) -> dict[str, str]:
    """Generate a tailored, professional English Reel comment, Cold DM, and Cold Email for a niche prospect."""
    from src.llm import call_llm_json

    if is_demo_mode():
        return {
            "reel_comment": "Great breakdown! Automating this workflow with a custom web portal saves teams hours every week.",
            "cold_dm": f"Hi @{username}, loved your recent Reel on {reel_caption[:40] or 'growth'}. I build custom Web Apps & AI automation portals for businesses looking to scale without manual ops. Happy to share a quick 2-min mockup tailored for your team—open to taking a look?",
            "email_subject": f"Quick workflow automation idea for {username}",
            "email_body": f"Hi {username} team,\n\nI came across your recent Reel and noticed you're scaling fast. I help businesses replace manual spreadsheets and fragmented tools with custom Web Apps and AI lead automation.\n\nWould you be open to a quick 10-minute walkthrough of a tailored prototype?\n\nBest,\nPiyush\npiyushshri253@gmail.com | +91 9205876880",
        }

    prompt = f"""You are Dev, Senior B2B Sales Strategist for Piyush (@piyushshri253 — Custom Web Apps, SaaS MVPs & AI Automation).

PROSPECT PROFILE: @{username}
BIO: {bio[:250] or 'Business / Creator in tech or service niche'}
HIGH-ENGAGEMENT REEL CAPTION: {reel_caption[:300] or 'Business growth & operations'}

Write 100% crisp, natural, executive **ENGLISH** outreach (NO spammy buzzwords, NO Hinglish):
1. "reel_comment": Thoughtful, value-adding 1-2 line comment referencing their Reel so viewers & the creator check @piyushshri253's profile (no pushy links).
2. "cold_dm": Personalized 3-line Instagram DM offering a free 2-min custom Web App / AI automation audit.
3. "email_subject": Short curiosity-driven B2B email subject.
4. "email_body": Professional 60-word cold email with Piyush's contact (piyushshri253@gmail.com | +91 9205876880).

Return ONLY JSON with keys: "reel_comment", "cold_dm", "email_subject", "email_body"."""
    return call_llm_json(prompt, system_role="You are a B2B SaaS & Web App Sales Strategist writing in fluent English.")
