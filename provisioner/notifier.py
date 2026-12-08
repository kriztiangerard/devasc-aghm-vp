"""Webex summary (owner: Member 4)."""
import requests


def format_summary(results):
    if not results:
        return "**Provisioning run:** no pending requests."
    lines = [f"- {ticket_id}: **{status}** ({detail[:200]})"
             for ticket_id, status, detail in results]
    return "\n".join(["**Provisioning run**", ""] + lines)


def send_summary(token, room_id, text):
    requests.post("https://webexapis.com/v1/messages",
                  headers={"Authorization": f"Bearer {token}"},
                  json={"roomId": room_id, "markdown": text},
                  timeout=10).raise_for_status()
