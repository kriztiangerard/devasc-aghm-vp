from unittest.mock import patch

import pytest
import requests

from mock_api.app import create_app
from provisioner import api_client


def test_fetch_uses_verification_and_timeout():
    with patch("provisioner.api_client.requests.get") as get:
        get.return_value.json.return_value = []
        assert api_client.fetch_pending("https://x", "ca.pem") == []
        assert get.call_args.kwargs["verify"] == "ca.pem"
        assert get.call_args.kwargs["timeout"] == 10


def test_fetch_error_is_raised():
    with patch("provisioner.api_client.requests.get", side_effect=requests.Timeout):
        with pytest.raises(requests.Timeout):
            api_client.fetch_pending("https://x")


def test_completed_ticket_is_not_pending():
    client = create_app([{"id": "REQ-001", "status": "pending"}]).test_client()
    assert client.patch("/requests/REQ-001", json={"status": "completed"}).status_code == 200
    assert client.get("/requests?status=pending").get_json() == []
