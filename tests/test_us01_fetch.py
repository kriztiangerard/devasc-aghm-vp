"""US-01: pending tickets are fetched over verified HTTPS."""
import socket
from unittest.mock import patch

import pytest
import requests

from provisioner import api_client, main


@pytest.mark.parametrize("url, verify", [("http://x", True), ("https://x", False)])
def test_insecure_settings_are_refused(url, verify):
    with patch("provisioner.api_client.requests.get") as get:
        with pytest.raises(ValueError):
            api_client.fetch_pending(url, verify)
        get.assert_not_called()


def test_only_pending_tickets_are_returned():
    with patch("provisioner.api_client.requests.get") as get:
        get.return_value.json.return_value = [
            {"id": "REQ-001", "status": "pending"}, {"id": "REQ-002", "status": "completed"}, "junk"]
        assert [t["id"] for t in api_client.fetch_pending("https://x")] == ["REQ-001"]


def test_reply_that_is_not_a_list_is_an_error():
    with patch("provisioner.api_client.requests.get") as get:
        get.return_value.json.return_value = {"error": "oops"}
        with pytest.raises(ValueError):
            api_client.fetch_pending("https://x")


def test_trusted_certificate_is_accepted(https_api):
    url, ca, _ = https_api
    assert [t["id"] for t in api_client.fetch_pending(url, ca)] == ["REQ-001", "REQ-002", "REQ-003"]


def test_untrusted_certificate_is_refused(https_api):
    url, _, _ = https_api
    with pytest.raises(requests.exceptions.SSLError):
        api_client.fetch_pending(url)


def test_silent_server_times_out(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "localhost")
    monkeypatch.setattr(api_client, "TIMEOUT", 0.5)
    with socket.socket() as silent:  # accepts connections but never answers
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        with pytest.raises(requests.Timeout):
            api_client.fetch_pending(f"https://localhost:{silent.getsockname()[1]}")


def test_unreachable_api_gives_a_clear_error(monkeypatch):
    monkeypatch.setenv("API_URL", "https://localhost:5000")
    with patch("provisioner.api_client.requests.get",
               side_effect=requests.ConnectionError("refused")):
        with pytest.raises(SystemExit, match="cannot connect"):
            main.main(["--dry-run"])
