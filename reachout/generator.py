from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from reachout.contacts import Contact


@dataclass(frozen=True)
class EmailDraft:
    subject: str
    body: str
    provider: str


def _fallback_draft(contact: Contact, sender_name: str) -> EmailDraft:
    org = contact.organization or "your group"
    topic = contact.context or "your research"
    subject = f"Summer Research Internship Inquiry — {org}"
    body = (
        f"Dear {contact.name},\n\n"
        f"I am reaching out regarding your work on {topic} at {org}. "
        f"I would love to explore a potential research internship opportunity in your group "
        f"and can share my CV if this aligns with your current projects.\n\n"
        f"Best regards,\n{sender_name}"
    )
    return EmailDraft(subject=subject, body=body, provider="fallback")


def _build_prompt(contact: Contact, sender_name: str, fetched_context: str) -> str:
    ctx_snippet = (fetched_context or "").strip()[:1800] or "No webpage context available."
    return (
        "Write a cold email from a student applying for a foreign research internship.\n"
        "Return ONLY valid JSON with two string keys: \"subject\" and \"body\".\n\n"
        "Strict rules:\n"
        "- Length: 3 to 5 short sentences total (zero fluff).\n"
        "- Do NOT start with \"I hope you are well\" or generic pleasantries.\n"
        "- Do NOT claim anything is attached (never write \"attached my CV/details\"). "
        "Instead, briefly offer to share the CV if relevant.\n"
        "- Do NOT mention sponsorship, collaboration buzzwords, or marketing language.\n"
        "- Reference exactly ONE specific detail, paper, lab focus, or project from the context below.\n"
        "- Plain, respectful academic tone.\n\n"
        f"Recipient Name: {contact.name}\n"
        f"Organization: {contact.organization}\n"
        f"Topic/Notes: {contact.context}\n"
        f"Fetched Page Context:\n{ctx_snippet}\n\n"
        f"Sender Name: {sender_name}"
    )


def _parse_json_draft(raw: str) -> tuple[str, str] | None:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines and lines[-1].strip().startswith("```") else lines[1:]).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    subject = str(data.get("subject", "")).strip()
    body = str(data.get("body", "")).strip()
    if not subject or not body:
        return None
    return subject, body


def _call_groq(prompt: str) -> EmailDraft | None:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You write concise, grounded academic emails and output strict JSON."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ReachoutCLI/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        parsed = _parse_json_draft(content)
        if parsed:
            return EmailDraft(subject=parsed[0], body=parsed[1], provider=f"groq:{model}")
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return None
    return None


def _call_gemini(prompt: str) -> EmailDraft | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _parse_json_draft(content)
        if parsed:
            return EmailDraft(subject=parsed[0], body=parsed[1], provider=f"gemini:{model}")
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return None
    return None


def generate_email(contact: Contact, sender_name: str, fetched_context: str = "") -> EmailDraft:
    prompt = _build_prompt(contact, sender_name, fetched_context)
    for caller in (_call_groq, _call_gemini):
        draft = caller(prompt)
        if draft:
            return draft
    return _fallback_draft(contact, sender_name)


def generate_draft(
    contact: Contact,
    fetched_context: str = "",
    sender_name: str = "",
    purpose: str = "",
) -> EmailDraft:
    return generate_email(contact, sender_name, fetched_context)