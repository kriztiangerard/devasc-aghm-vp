"""Batch processing (owner: Member 4). One bad request never stops the others."""
from .builder import BUILDERS
from .validator import DEFAULT_PROTECTED, validate


def process(tickets, apply, verify, protected=DEFAULT_PROTECTED):
    results = []
    for req in tickets:
        ticket_id = req.get("id", "unknown")
        errors = validate(req, protected)
        if errors:
            results.append((ticket_id, "rejected", "; ".join(errors)))
            continue
        try:
            apply(BUILDERS[req["type"]](req))
            if not verify(req):
                raise RuntimeError("read-back does not match the request")
            results.append((ticket_id, "completed", "applied and verified"))
        except Exception as exc:
            results.append((ticket_id, "failed", str(exc)))
    return results
