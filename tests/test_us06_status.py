"""US-06: each ticket gets a final status and is not processed again."""
from unittest.mock import MagicMock, patch

import pytest
import requests

from mock_api.app import create_app
from provisioner import api_client, main, netconf_client, notifier


def test_update_is_retried():
    with patch("provisioner.api_client.requests.patch",
               side_effect=[requests.Timeout, MagicMock()]) as send, \
            patch("provisioner.api_client.time.sleep"):
        api_client.update_status("https://x", "REQ-001", "completed", "ok")
        assert send.call_count == 2


@pytest.mark.parametrize("error, attempts", [(requests.ConnectionError, 3),
                                             (requests.exceptions.SSLError, 1)])
def test_update_gives_up(error, attempts):
    with patch("provisioner.api_client.requests.patch", side_effect=error) as send, \
            patch("provisioner.api_client.time.sleep"):
        with pytest.raises(error):
            api_client.update_status("https://x", "REQ-001", "completed", "ok")
        assert send.call_count == attempts


def test_final_status_cannot_change():
    client = create_app([{"id": "REQ-001", "status": "pending"}]).test_client()
    codes = [client.patch("/requests/REQ-001", json={"status": s}).status_code
             for s in ("failed", "failed", "completed")]
    assert codes == [200, 200, 409]


@pytest.mark.parametrize("body", [{"status": "pending"}, {"status": ["x"]}, ["x"], None])
def test_invalid_update_is_refused(body):
    client = create_app([{"id": "REQ-001", "status": "pending"}]).test_client()
    assert client.patch("/requests/REQ-001", json=body).status_code == 400


def test_unknown_ticket_is_not_found():
    client = create_app([]).test_client()
    assert client.patch("/requests/REQ-999", json={"status": "failed"}).status_code == 404


def test_run_records_each_status_and_does_not_repeat(https_api, monkeypatch):
    url, ca, tickets = https_api
    for name in ("DEVICE_HOST", "DEVICE_USER", "DEVICE_PASS",
                 "WEBEX_TOKEN", "WEBEX_ROOM_ID"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("API_URL", url)
    monkeypatch.setenv("API_CA_CERT", ca)
    monkeypatch.delenv("PROTECTED_INTERFACES", raising=False)
    applied, summaries = [], []

    def apply(session, xml):
        if "Loopback9" in xml:
            raise RuntimeError("device said no")
        applied.append(xml)

    monkeypatch.setattr(netconf_client, "connect", lambda env: MagicMock())
    monkeypatch.setattr(netconf_client, "apply", apply)
    monkeypatch.setattr(netconf_client, "verify", lambda session, req: True)
    monkeypatch.setattr(notifier, "send_summary",
                        lambda token, room, text: summaries.append(text))

    main.main([])
    assert [t["status"] for t in tickets] == ["completed", "rejected", "failed"]
    assert len(applied) == 1

    main.main([])  # second run: nothing is pending
    assert len(applied) == 1
    assert "no pending requests" in summaries[-1]


def test_unreachable_device_leaves_tickets_pending(https_api, monkeypatch):
    url, ca, tickets = https_api
    for name in ("DEVICE_HOST", "DEVICE_USER", "DEVICE_PASS",
                 "WEBEX_TOKEN", "WEBEX_ROOM_ID"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("API_URL", url)
    monkeypatch.setenv("API_CA_CERT", ca)
    monkeypatch.setattr(netconf_client, "connect",
                        MagicMock(side_effect=OSError("no route")))
    with pytest.raises(SystemExit, match="Device connection error"):
        main.main([])
    assert {t["status"] for t in tickets} == {"pending"}
