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

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "offers", "brand-voice"])
    hist_block = "\n".join(conversation_history or []) or f"Client: {client_message}"
    who = f" (@{sender_name})" if sender_name else ""
    prompt = f"""{ctx}

FULL RECENT CONVERSATION{who} ON {channel.upper()}:
{hist_block}

LATEST CLIENT MESSAGE TO REPLY TO:
"{client_message}"

Think smartly like Piyush himself chatting on Instagram DM. Do NOT send a robotic template!
Rules:
1. Read the FULL RECENT CONVERSATION carefully — NEVER repeat a question you already asked or that the client already answered.
2. Reply directly & specifically to what they just wrote in 2-4 crisp Hinglish lines.
3. Progress the conversation naturally:
   - If they just said "Hi" / "WEB" / "Info" -> greet warmly & ask what business they run and what manual work bothers them.
   - If they shared their business/problem -> suggest 1 concrete custom Web App feature for their exact niche and ask if they'd like a free 2-min demo/blueprint.
   - If they asked about price, timeline, or next steps -> give a realistic range/timeline and invite them for a quick 15-min call on +91 9205876880 or piyushshri253@gmail.com.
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
