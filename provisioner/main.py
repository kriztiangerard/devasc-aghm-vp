"""Command-line entry point (owner: Member 1)."""
import argparse
import os
import sys

import requests

from . import api_client, netconf_client, notifier
from .builder import BUILDERS
from .processor import process
from .validator import (
    DEFAULT_PROTECTED,
    TICKET_ID_ERROR,
    valid_ticket_id,
    validate_ticket,
)


def describe(exc):
    """Turn an API error into a message an operator can act on."""
    if isinstance(exc, requests.exceptions.SSLError):
        return f"server certificate is not trusted, check API_CA_CERT ({exc})"
    if isinstance(exc, requests.Timeout):
        return f"no answer from the API within {api_client.TIMEOUT} seconds"
    if isinstance(exc, requests.ConnectionError):
        return f"cannot connect to the API, is it running? ({exc})"
    return str(exc)


def record(api_url, result, ca):
    """Write one result back to its ticket. Returns (result, saved)."""
    ticket_id, status, detail = result

    # No API update is possible without a valid ticket identifier.
    if not valid_ticket_id(ticket_id):
        print(repr(ticket_id), status, detail)
        print(
            f"Could not update {ticket_id!r}: {TICKET_ID_ERROR}",
            file=sys.stderr,
        )
        return (
            ticket_id,
            status,
            f"{detail}; TICKET NOT UPDATED",
        ), False

    print(ticket_id, status, detail)
    try:
        api_client.update_status(api_url, ticket_id, status, detail, ca)
    except (OSError, ValueError) as exc:
        print(f"Could not update {ticket_id}: {describe(exc)}", file=sys.stderr)
        return (ticket_id, status, f"{detail}; TICKET NOT UPDATED"), False
    return result, True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Provision pending VLAN/interface tickets")
    parser.add_argument("--dry-run", action="store_true",
                        help="validate and print XML; change nothing")
    args = parser.parse_args(argv)

    env = os.environ
    api_url = env.get("API_URL", "https://localhost:5000")
    ca = env.get("API_CA_CERT") or True  # certificate checking is always on
    listed = env.get("PROTECTED_INTERFACES")
    protected = tuple(p.strip() for p in listed.split(",")) if listed else DEFAULT_PROTECTED

    try:
        tickets = api_client.fetch_pending(api_url, ca)
    except (OSError, ValueError) as exc:  # requests errors are OSError subclasses
        sys.exit(f"Cannot read tickets: {describe(exc)}")

    if args.dry_run:
        for req in tickets:
            errors = validate_ticket(req, protected)
            ticket_id = (
                req.get("id", "unknown")
                if isinstance(req, dict)
                else "unknown"
            )
            display_id = (
                ticket_id
                if valid_ticket_id(ticket_id)
                else repr(ticket_id)
            )
            print(display_id, errors or BUILDERS[req["type"]](req))
        return

    missing = [k for k in ("DEVICE_HOST", "DEVICE_USER", "DEVICE_PASS",
                           "WEBEX_TOKEN", "WEBEX_ROOM_ID") if not env.get(k)]
    if missing:
        sys.exit(f"Missing environment variables: {', '.join(missing)}")

    results = []
    problems = 0
    if tickets:
        try:
            with netconf_client.connect(env) as session:
                # One ticket at a time, so each status is saved as soon as it is known
                # and an interrupted run does not repeat the finished tickets.
                for req in tickets:
                    [result] = process(
                        [req],
                        lambda xml: netconf_client.apply(session, xml),
                        lambda r: netconf_client.verify(session, r),
                        protected)
                    result, saved = record(api_url, result, ca)
                    results.append(result)
                    problems += not saved
        except Exception as exc:  # unprocessed tickets stay pending
            if not results:
                sys.exit(f"Device connection error: {exc}")
            print(f"Device connection error: {exc}", file=sys.stderr)
            problems += 1

    try:
        notifier.send_summary(env["WEBEX_TOKEN"], env["WEBEX_ROOM_ID"],
                              notifier.format_summary(results))
    except OSError as exc:
        sys.exit(f"Webex summary failed: {exc}")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
