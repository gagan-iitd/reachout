from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from reachout.contacts import Contact


@dataclass
class EmailDraft:
    subject: str
    body: str
    provider: str


def _fallback_draft(contact: Contact, sender_name: str, purpose: str) -> EmailDraft:
    subject = f"{purpose}: {contact.organization}"
    body = (
        f"Dear {contact.name},\n\n"
        f"I came across your work in {contact.context} at {contact.organization} and wanted to "
        f"reach out regarding {purpose.lower()}.\n\n"
        f"I have attached my details for your review and would appreciate any guidance or next steps.\n\n"
        f"Best regards,\n{sender_name}"
    )
    return EmailDraft(subject=subject, body=body, provider="fallback")


def _call_groq(prompt: str, api_key: str, model: str) -> tuple[str, str]:
    payload = {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You write concise, grounded outreach emails. Return ONLY valid JSON with keys "
                    "'subject' and 'body'. Never invent papers, awards, or facts not present in the prompt."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ReachoutBot/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    return str(parsed["subject"]).strip(), str(parsed["body"]).strip()


def _call_gemini(prompt: str, api_key: str, model: str) -> tuple[str, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(content)
    return str(parsed["subject"]).strip(), str(parsed["body"]).strip()


def generate_draft(
    contact: Contact,
    url_context: str,
    sender_name: str,
    purpose: str = "Research / Sponsorship Inquiry",
) -> EmailDraft:
    grounded_note = url_context.strip() or "No webpage text retrieved; rely ONLY on CSV context."
    prompt = (
        f"Sender: {sender_name}\n"
        f"Purpose: {purpose}\n"
        f"Recipient: {contact.name} ({contact.organization})\n"
        f"CSV context: {contact.context}\n"
        f"URL: {contact.url}\n"
        f"Grounded webpage excerpt: {grounded_note}\n\n"
        "Write a short, respectful email with JSON keys 'subject' and 'body'. "
        "Reference only facts explicitly present above."
    )

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        try:
            subj, body = _call_groq(prompt, groq_key, model)
            if subj and body:
                return EmailDraft(subject=subj, body=body, provider=f"groq:{model}")
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError, OSError):
            pass

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        try:
            subj, body = _call_gemini(prompt, gemini_key, model)
            if subj and body:
                return EmailDraft(subject=subj, body=body, provider=f"gemini:{model}")
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError, OSError):
            pass

    return _fallback_draft(contact, sender_name, purpose)