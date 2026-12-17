"""Ticket API client (owner: Member 1). Every call uses HTTPS with certificate checking."""
import logging
import time
from urllib.parse import quote

import requests

from .validator import TICKET_ID_ERROR, valid_ticket_id

TIMEOUT = 10  # seconds
UPDATE_ATTEMPTS = 3
log = logging.getLogger(__name__)


def _base_url(api_url, verify):
    """Refuse plain HTTP and switched-off certificate checking."""
    if not api_url.lower().startswith("https://"):
        raise ValueError("API_URL must start with https://")
    if not verify:
        raise ValueError("certificate verification cannot be turned off")
    return api_url.rstrip("/")


def fetch_pending(api_url, verify=True):
    """Return the pending tickets only. verify is True or a CA certificate path."""
    r = requests.get(f"{_base_url(api_url, verify)}/requests",
                     params={"status": "pending"}, verify=verify, timeout=TIMEOUT)
    r.raise_for_status()
    tickets = r.json()
    if not isinstance(tickets, list):
        raise ValueError("ticket API did not return a list")
    # Do not rely on the server filter alone: a finished ticket must never run again.
    pending = [t for t in tickets
               if isinstance(t, dict) and t.get("status") == "pending"]
    if len(pending) != len(tickets):
        log.warning("Ignored %d entries that are not pending tickets",
                    len(tickets) - len(pending))
    return pending


def update_status(api_url, ticket_id, status, detail, verify=True):
    """Record the final status, retrying if the API is briefly unreachable."""
    if not valid_ticket_id(ticket_id):
        raise ValueError(TICKET_ID_ERROR)

    url = f"{_base_url(api_url, verify)}/requests/{quote(str(ticket_id), safe='')}"
    for attempt in range(1, UPDATE_ATTEMPTS + 1):
        try:
            requests.patch(url, json={"status": status, "detail": detail},
                           verify=verify, timeout=TIMEOUT).raise_for_status()
            return
        except requests.exceptions.SSLError:
            raise  # an untrusted certificate will not fix itself
        except (requests.ConnectionError, requests.Timeout):
            if attempt == UPDATE_ATTEMPTS:
                raise
            time.sleep(attempt)
