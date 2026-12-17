"""Batch processing (owner: Member 4). One bad request never stops the others."""

from .builder import BUILDERS
from .validator import DEFAULT_PROTECTED, validate_ticket


def process(tickets, apply, verify, protected=DEFAULT_PROTECTED):
    results = []

    for req in tickets:
        # Safely retrieve the ticket ID from malformed requests.
        ticket_id = (
            req.get("id", "unknown")
            if isinstance(req, dict)
            else "unknown"
        )

        # Validate before attempting network configuration.
        errors = validate_ticket(req, protected)

        if errors:
            results.append(
                (ticket_id, "rejected", "; ".join(errors))
            )
            continue

        try:
            # Generate XML and apply the configuration.
            apply(BUILDERS[req["type"]](req))

            # Verify that the actual configuration matches the request.
            if not verify(req):
                raise RuntimeError(
                    "read-back does not match the request"
                )

            results.append(
                (ticket_id, "completed", "applied and verified")
            )

        except Exception as exc:
            # Record the failure without interrupting the batch.
            results.append(
                (ticket_id, "failed", str(exc))
            )

    return results
