"""Mock ticketing API (owner: Member 1). Restart it to reset the tickets."""
import json
from pathlib import Path

from flask import Flask, jsonify, request

STATUSES = {"completed", "rejected", "failed"}


def create_app(tickets=None):
    app = Flask(__name__)
    if tickets is None:
        tickets = json.loads(Path(__file__).with_name("tickets.json").read_text())

    @app.get("/requests")
    def list_requests():
        status = request.args.get("status")
        return jsonify([t for t in tickets if not status or t["status"] == status])

    @app.patch("/requests/<ticket_id>")
    def update_request(ticket_id):
        body = request.get_json(silent=True)
        status = body.get("status") if isinstance(body, dict) else None
        if not isinstance(status, str) or status not in STATUSES:
            return jsonify(error="invalid status"), 400
        for ticket in tickets:
            if ticket["id"] == ticket_id:
                # A final status never changes. Repeating it is allowed for retries.
                if ticket["status"] not in ("pending", status):
                    return jsonify(error=f"ticket is already {ticket['status']}"), 409
                ticket.update(status=status, detail=str(body.get("detail", ""))[:500])
                return jsonify(ticket)
        return jsonify(error="not found"), 404

    return app


if __name__ == "__main__":
    if not (Path("cert.pem").exists() and Path("key.pem").exists()):
        raise SystemExit("cert.pem and key.pem not found here. See README, Setup.")
    create_app().run(port=5000, ssl_context=("cert.pem", "key.pem"))
