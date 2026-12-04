"""Agent 7: Client Lead DM & Comment Auto-Responder."""

from __future__ import annotations

from src.knowledge_loader import format_knowledge_context, load_knowledge_base
from src.llm import call_llm, is_demo_mode


def generate_lead_reply(client_message: str, channel: str = "dm") -> str:
    """Generate a tailored Hinglish/English DM reply to qualify a Web App client lead."""
    if is_demo_mode():
        return (
            "Hey! Thanks for reaching out 🙌\n"
            "Main Piyush hoon — hum businesses ke liye custom Web Apps, Dashboards aur Automation systems banate hain.\n\n"
            "Aap kis type ke business/startup ke liye Web App dekh rahe hain, aur aapko main features kya chahiye? "
            "Aap mujhe yahan DM kar sakte hain ya piyushshri253@gmail.com / +91 9205876880 par bhi connect kar sakte hain!"
        )

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "offers", "brand-voice"])
    prompt = f"""{ctx}

INCOMING CLIENT MESSAGE ({channel.upper()}):
"{client_message}"

Write a warm, concise, high-converting private DM reply in natural Hinglish (matching brand-voice):
1. Thank them and acknowledge their comment/message.
2. Ask 2 short qualifying questions (business type + key features/timeline).
3. Offer a free 15-min Web App Blueprint / Quote call and include contact (piyushshri253@gmail.com / 9205876880)."""
    return call_llm(prompt, system_role="You are Piyush's Client Lead Qualification Agent.")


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
