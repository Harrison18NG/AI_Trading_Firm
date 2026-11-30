"""Deliver the Daily pick: Telegram bot, email (SMTP), and always a copy in the outbox.

  configured(settings)                  which channels have every setting they need
  deliver(message, settings, send, mock, transport)
        outbox   always: reports/outbox/<date>_<ticker>.html / .txt / .md (what would be sent)
        send     only when send=True AND not mock AND the channel is configured. Otherwise nothing leaves the machine.

`transport` is injectable so tests (and the app's preview) never touch the network. The real one posts to the
Telegram Bot API (sendMessage + the full note as a document) and sends a text+HTML email over SMTP with TLS.
Secrets are passed to the sender only; they never appear in a message, a log line or an error text.
"""
import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import config

OUTBOX = config.BASE_DIR / "reports" / "outbox"
TELEGRAM_LIMIT = 4096          # characters per Telegram message (Bot API)


def configured(settings):
    t, e = settings.get("telegram") or {}, settings.get("email") or {}
    out = []
    if t.get("token") and t.get("chat_id"):
        out.append("telegram")
    if e.get("host") and e.get("user") and e.get("password") and e.get("to"):
        out.append("email")
    return out


class RealTransport:
    """The only code that talks to the outside world."""

    def telegram(self, token, chat_id, text, document_name, document_text):
        import requests

        base = f"https://api.telegram.org/bot{token}"
        r = requests.post(f"{base}/sendMessage", timeout=20, data={
            "chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true"})
        _ok(r, "Telegram message")          # the message failing is a failed send (raised)
        if document_text:                   # the attachment failing after the message went out is only a warning,
            try:                            # so a retry never sends the message twice
                r = requests.post(f"{base}/sendDocument", timeout=30, data={"chat_id": chat_id},
                                  files={"document": (document_name, document_text.encode("utf-8"), "text/markdown")})
                _ok(r, "Telegram document")
            except Exception as e:
                return f"message sent, but the attachment failed: {e}"
        return None

    def email(self, cfg, msg):
        ctx = ssl.create_default_context()
        if int(cfg["port"]) == 465:
            with smtplib.SMTP_SSL(cfg["host"], int(cfg["port"]), context=ctx, timeout=30) as s:
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["host"], int(cfg["port"]), timeout=30) as s:
                s.starttls(context=ctx)
                s.login(cfg["user"], cfg["password"])
                s.send_message(msg)


def chats_from_updates(updates):
    """The chats that have messaged the bot, from a getUpdates reply: [{id, name, kind}], newest first, no repeats.
    Pure (tested without the network)."""
    seen, out = set(), []
    for u in reversed((updates or {}).get("result") or []):
        msg = u.get("message") or u.get("edited_message") or u.get("channel_post") or u.get("my_chat_member") or {}
        chat = msg.get("chat") or {}
        cid = chat.get("id")
        if cid is None or cid in seen:
            continue
        seen.add(cid)
        name = chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) \
            or (f"@{chat['username']}" if chat.get("username") else "")
        out.append({"id": cid, "name": name, "kind": chat.get("type", "")})
    return out


def telegram_updates(token):
    """The bot's recent updates (getUpdates). Network; the token is only in the URL, never in an error text."""
    import requests

    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20)
    _ok(r, "Telegram getUpdates")
    return r.json()


def _ok(resp, what):
    if resp.status_code != 200:
        try:
            desc = resp.json().get("description", "")
        except Exception:
            desc = ""
        raise RuntimeError(f"{what} failed: HTTP {resp.status_code} {desc}".strip())


def _scrub(text, settings):
    """Remove any secret from an error text before it is stored or shown."""
    out = str(text)
    for v in (settings.get("telegram", {}).get("token"), settings.get("email", {}).get("password")):
        if v:
            out = out.replace(v, "***")
    return out[:300]


def email_message(message, cfg):
    msg = EmailMessage()
    msg["Subject"] = message["subject"]
    msg["From"] = cfg.get("from") or cfg["user"]
    msg["To"] = cfg["to"]
    msg.set_content(message["plain"])
    msg.add_alternative(message["html"], subtype="html")
    return msg


def write_outbox(message, folder=None):
    folder = Path(folder or OUTBOX)   # looked up at call time (tests point OUTBOX elsewhere)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{message['date']}_{re.sub(r'[^A-Za-z0-9]', '', message.get('ticker') or 'nopick')}"
    paths = {"html": folder / f"{stem}.html", "telegram": folder / f"{stem}_telegram.txt", "note": folder / f"{stem}.md"}
    paths["html"].write_text(message["html"], encoding="utf-8")
    paths["telegram"].write_text(message["telegram"], encoding="utf-8")
    paths["note"].write_text(message["note_md"], encoding="utf-8")
    return [str(p) for p in paths.values()]


def deliver(message, settings, send=False, mock=False, transport=None, outbox=None, only=None):
    """Write the outbox copy, then send to each configured channel only if send and not mock.
    Returns {"outbox": [...], "sent": [...], "errors": [...], "skipped": "<why nothing was sent>" | None}."""
    out = {"outbox": write_outbox(message, outbox), "sent": [], "errors": [], "skipped": None}
    channels = [c for c in configured(settings) if only is None or c in only]
    if mock:
        out["skipped"] = "Mock mode: sends nothing"
        return out
    if not send:
        out["skipped"] = "Preview only: not sent"
        return out
    if not channels:
        out["skipped"] = "No channel set up yet (Telegram or email in .env)"
        return out
    transport = transport or RealTransport()
    for ch in channels:
        try:
            if ch == "telegram":
                t = settings["telegram"]
                warn = transport.telegram(t["token"], t["chat_id"], message["telegram"],
                                          f"{message['date']}_{message.get('ticker') or 'nopick'}.md", message["note_md"])
                if warn:
                    out["errors"].append(f"telegram: {_scrub(warn, settings)}")
            else:
                transport.email(settings["email"], email_message(message, settings["email"]))
            out["sent"].append(ch)
        except Exception as e:   # one channel failing must not stop the other
            out["errors"].append(f"{ch}: {_scrub(e, settings)}")
    return out
