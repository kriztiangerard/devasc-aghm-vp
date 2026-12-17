"""Webex summary (owner: Member 4)."""

import re

import requests


DETAIL_LIMIT = 200
DEFAULT_DETAIL = "No details provided"


def _escape_markdown(text):
    """Escape Markdown-sensitive characters in dynamic text."""
    return re.sub(
        r"([\\`*_{}\[\]()#|<>~])",
        r"\\\1",
        text
    )


def _format_detail(detail):
    """Normalize and safely format a provisioning result detail."""
    if detail is None:
        return DEFAULT_DETAIL

    # Normalize whitespace and multiline details.
    text = " ".join(str(detail).split())

    if not text:
        return DEFAULT_DETAIL

    # Preserve the existing detail length limit.
    text = text[:DETAIL_LIMIT]

    return _escape_markdown(text)


def format_summary(results):
    """Generate one consolidated provisioning summary."""
    if not results:
        return "**Provisioning run:** no pending requests."

    lines = ["**Provisioning run**", ""]

    for ticket_id, status, detail in results:
        safe_id = _escape_markdown(
            " ".join(str(ticket_id).split())
        )
        safe_status = _escape_markdown(
            " ".join(str(status).split())
        )
        safe_detail = _format_detail(detail)

        lines.append(
            f"- {safe_id}: **{safe_status}** ({safe_detail})"
        )

    return "\n".join(lines)


def send_summary(token, room_id, text):
    """Send one provisioning summary to the Webex space."""
    requests.post(
        "https://webexapis.com/v1/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={"roomId": room_id, "markdown": text},
        timeout=10
    ).raise_for_status()