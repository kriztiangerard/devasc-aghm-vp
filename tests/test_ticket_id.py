"""BUG-US05-002: Ticket identifier validation and status-update protection."""

from unittest.mock import Mock, patch

import pytest

from provisioner import api_client, main
from provisioner.processor import process


GOOD = {
    "id": "REQ-001",
    "type": "vlan",
    "vlan_id": 110,
    "name": "SALES",
    "status": "pending",
}


INVALID_IDS = [
    None,
    "",
    "unknown",
    "req-001",
    "REQ-01",
    "REQ-1234567",
    " REQ-001",
    "REQ-001 ",
    "REQ-001\n",
    "REQ-001\r\n",
    "REQ-\u0661\u0662\u0663",
    "REQ-ABC",
    "REQ-123/456",
    123,
    True,
    [],
    {},
]


@pytest.mark.parametrize("ticket_id", INVALID_IDS)
def test_invalid_ticket_id_is_rejected(ticket_id):
    request = {**GOOD, "id": ticket_id}

    apply = Mock()
    verify = Mock(return_value=True)

    results = process([request], apply, verify)

    assert len(results) == 1
    assert results[0][1] == "rejected"
    assert "ticket id" in results[0][2].lower()

    apply.assert_not_called()
    verify.assert_not_called()


def test_missing_ticket_id_is_rejected():
    request = {
        key: value
        for key, value in GOOD.items()
        if key != "id"
    }

    apply = Mock()
    verify = Mock(return_value=True)

    results = process([request], apply, verify)

    assert len(results) == 1
    assert results[0][1] == "rejected"
    assert "ticket id" in results[0][2].lower()

    apply.assert_not_called()
    verify.assert_not_called()


@pytest.mark.parametrize(
    "ticket_id",
    [
        "REQ-001",
        "REQ-1234",
        "REQ-12345",
        "REQ-123456",
    ],
)
def test_valid_ticket_id_is_accepted(ticket_id):
    request = {**GOOD, "id": ticket_id}

    apply = Mock()
    verify = Mock(return_value=True)

    results = process([request], apply, verify)

    assert results == [
        (ticket_id, "completed", "applied and verified")
    ]

    apply.assert_called_once()
    verify.assert_called_once_with(request)


def test_invalid_identifiers_do_not_stop_batch():
    missing_id = {
        key: value
        for key, value in GOOD.items()
        if key != "id"
    }

    last = {
        **GOOD,
        "id": "REQ-002",
        "vlan_id": 120,
        "name": "HR",
    }

    tickets = [
        GOOD,
        missing_id,
        {**GOOD, "id": None},
        {**GOOD, "id": ""},
        {**GOOD, "id": "unknown"},
        last,
    ]

    apply = Mock()
    verify = Mock(return_value=True)

    results = process(tickets, apply, verify)

    assert len(results) == 6

    assert [result[1] for result in results] == [
        "completed",
        "rejected",
        "rejected",
        "rejected",
        "rejected",
        "completed",
    ]

    assert results[0][0] == "REQ-001"
    assert results[-1][0] == "REQ-002"

    assert apply.call_count == 2
    assert verify.call_count == 2


@pytest.mark.parametrize("ticket_id", INVALID_IDS)
def test_api_client_refuses_invalid_ticket_id(ticket_id):
    with patch("provisioner.api_client.requests.patch") as send:
        with pytest.raises(ValueError, match="ticket ID"):
            api_client.update_status(
                "https://localhost:5000",
                ticket_id,
                "rejected",
                "Invalid ticket identifier",
            )

        send.assert_not_called()


def test_api_client_accepts_valid_ticket_id():
    with patch("provisioner.api_client.requests.patch") as send:
        api_client.update_status(
            "https://localhost:5000",
            "REQ-001",
            "completed",
            "applied and verified",
        )

        send.assert_called_once()

        assert send.call_args.args[0] == (
            "https://localhost:5000/requests/REQ-001"
        )

        send.return_value.raise_for_status.assert_called_once()


@pytest.mark.parametrize("ticket_id", INVALID_IDS)
def test_record_skips_invalid_ticket_id(ticket_id):
    result = (
        ticket_id,
        "rejected",
        "Invalid ticket identifier",
    )

    with patch("provisioner.main.api_client.update_status") as update:
        recorded_result, saved = main.record(
            "https://localhost:5000",
            result,
            True,
        )

        assert saved is False
        assert recorded_result[1] == "rejected"
        assert "Invalid ticket identifier" in recorded_result[2]
        assert "TICKET NOT UPDATED" in recorded_result[2]

        update.assert_not_called()


def test_record_updates_valid_ticket_id():
    result = (
        "REQ-001",
        "completed",
        "applied and verified",
    )

    with patch("provisioner.main.api_client.update_status") as update:
        recorded_result, saved = main.record(
            "https://localhost:5000",
            result,
            True,
        )

        assert saved is True
        assert recorded_result == result

        update.assert_called_once_with(
            "https://localhost:5000",
            "REQ-001",
            "completed",
            "applied and verified",
            True,
        )


def test_dry_run_does_not_build_invalid_ticket():
    request = {**GOOD, "id": "unknown"}

    with patch(
        "provisioner.main.api_client.fetch_pending",
        return_value=[request],
    ):
        with patch.dict(
            main.BUILDERS,
            {"vlan": Mock()},
        ):
            builder = main.BUILDERS["vlan"]

            main.main(["--dry-run"])

            builder.assert_not_called()


def test_integrated_batch_skips_invalid_status_update(monkeypatch):
    """An invalid ID must not affect valid tickets in the same run."""

    for name in (
        "DEVICE_HOST",
        "DEVICE_USER",
        "DEVICE_PASS",
        "WEBEX_TOKEN",
        "WEBEX_ROOM_ID",
    ):
        monkeypatch.setenv(name, "test")

    monkeypatch.setenv("API_URL", "https://localhost:5000")
    monkeypatch.delenv("API_CA_CERT", raising=False)
    monkeypatch.delenv("PROTECTED_INTERFACES", raising=False)

    first = {**GOOD, "id": "REQ-001"}

    missing_id = {
        key: value
        for key, value in GOOD.items()
        if key != "id"
    }

    reserved = {
        **GOOD,
        "id": "REQ-002",
        "vlan_id": 1002,
    }

    failed = {
        **GOOD,
        "id": "REQ-003",
        "vlan_id": 120,
        "name": "FINANCE",
    }

    last = {
        **GOOD,
        "id": "REQ-004",
        "vlan_id": 130,
        "name": "HR",
    }

    tickets = [
        first,
        missing_id,
        reserved,
        failed,
        last,
    ]

    with (
        patch(
            "provisioner.main.api_client.fetch_pending",
            return_value=tickets,
        ),
        patch("provisioner.main.netconf_client.connect"),
        patch(
            "provisioner.main.netconf_client.apply",
            side_effect=[
                None,
                RuntimeError("device rejected configuration"),
                None,
            ],
        ) as apply,
        patch(
            "provisioner.main.netconf_client.verify",
            return_value=True,
        ) as verify,
        patch(
            "provisioner.api_client.requests.patch"
        ) as update,
        patch(
            "provisioner.main.notifier.send_summary"
        ) as notify,
    ):
        with pytest.raises(SystemExit) as exc:
            main.main([])

        # One rejected ticket could not be updated.
        assert exc.value.code == 1

        # Only eligible tickets reach device configuration.
        assert apply.call_count == 3
        assert verify.call_count == 2

        # First and final valid tickets were verified.
        assert [
            call.args[1]
            for call in verify.call_args_list
        ] == [first, last]

        # No PATCH request is sent for the missing identifier.
        assert update.call_count == 4

        endpoints = [
            call.args[0]
            for call in update.call_args_list
        ]

        assert endpoints == [
            "https://localhost:5000/requests/REQ-001",
            "https://localhost:5000/requests/REQ-002",
            "https://localhost:5000/requests/REQ-003",
            "https://localhost:5000/requests/REQ-004",
        ]

        # Validate the recorded status of every identifiable ticket.
        statuses = [
            call.kwargs["json"]["status"]
            for call in update.call_args_list
        ]

        assert statuses == [
            "completed",
            "rejected",
            "failed",
            "completed",
        ]

        # One consolidated summary includes all five results.
        notify.assert_called_once()

        summary = notify.call_args.args[2]

        assert "REQ-001" in summary
        assert "REQ-002" in summary
        assert "REQ-003" in summary
        assert "REQ-004" in summary
        assert "unknown" in summary
        assert "TICKET NOT UPDATED" in summary

        assert len([
            line
            for line in summary.splitlines()
            if line.startswith("- ")
        ]) == 5
