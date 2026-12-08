"""Ticket API client (owner: Member 1)."""
import requests


def fetch_pending(api_url, verify=True):
    r = requests.get(f"{api_url}/requests", params={"status": "pending"},
                     verify=verify, timeout=10)
    r.raise_for_status()
    return r.json()


def update_status(api_url, ticket_id, status, detail, verify=True):
    r = requests.patch(f"{api_url}/requests/{ticket_id}",
                       json={"status": status, "detail": detail},
                       verify=verify, timeout=10)
    r.raise_for_status()
