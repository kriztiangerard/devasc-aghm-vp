from unittest.mock import Mock

import pytest

from provisioner.processor import process


GOOD = {
    "id": "REQ-001",
    "type": "vlan",
    "vlan_id": 110,
    "name": "SALES"
}


# Original processor tests.
def test_one_failure_does_not_stop_the_batch():
    def apply(xml):
        if "BOOM" in xml:
            raise RuntimeError("device said no")

    tickets = [
        {**GOOD, "id": "REQ-001", "name": "BOOM"},
        {**GOOD, "id": "REQ-002", "vlan_id": 1},
        {**GOOD, "id": "REQ-003"}
    ]

    results = process(tickets, apply, lambda req: True)

    assert [r[1] for r in results] == [
        "failed", "rejected", "completed"
    ]


def test_failed_read_back_is_failed():
    assert process(
        [GOOD],
        lambda xml: None,
        lambda req: False
    )[0][1] == "failed"


# US-05: Regression tests for malformed requests.
@pytest.mark.parametrize("malformed", [None, "invalid", []])
def test_malformed_request_does_not_stop_batch(malformed):
    first = {**GOOD, "id": "REQ-001"}

    last = {
        **GOOD,
        "id": "REQ-003",
        "vlan_id": 120,
        "name": "HR"
    }

    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    results = process(
        [first, malformed, last],
        mock_apply,
        mock_verify
    )

    assert len(results) == 3

    assert [result[1] for result in results] == [
        "completed",
        "rejected",
        "completed"
    ]

    assert results[0][0] == "REQ-001"
    assert results[2][0] == "REQ-003"

    assert results[1][2]

    assert mock_apply.call_count == 2
    assert mock_verify.call_count == 2


# US-05: Additional processor test data.
INTERFACE = {
    "id": "REQ-004",
    "type": "interface",
    "interface": "Loopback100",
    "description": "Provisioned by API",
    "enabled": True,
}


# PROC-06: Empty batch.
def test_empty_batch():
    mock_apply = Mock()
    mock_verify = Mock()

    assert process([], mock_apply, mock_verify) == []

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-07: Successful VLAN provisioning.
def test_successful_vlan_processing():
    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    results = process([GOOD], mock_apply, mock_verify)

    assert results == [
        ("REQ-001", "completed", "applied and verified")
    ]

    mock_apply.assert_called_once()
    mock_verify.assert_called_once_with(GOOD)


# PROC-08: Successful interface provisioning.
def test_successful_interface_processing():
    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    results = process(
        [INTERFACE], mock_apply, mock_verify
    )

    assert results[0][0] == "REQ-004"
    assert results[0][1] == "completed"

    mock_apply.assert_called_once()
    mock_verify.assert_called_once_with(INTERFACE)


# PROC-09: Preserve request order.
def test_multiple_valid_requests_preserve_order():
    tickets = [
        {**GOOD, "id": "REQ-001", "vlan_id": 110},
        {**GOOD, "id": "REQ-002", "vlan_id": 120},
        {**GOOD, "id": "REQ-003", "vlan_id": 130},
    ]

    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    results = process(tickets, mock_apply, mock_verify)

    assert [r[0] for r in results] == ["REQ-001", "REQ-002", "REQ-003"]
    assert all(r[1] == "completed" for r in results)

    assert mock_apply.call_count == 3
    assert mock_verify.call_count == 3


# PROC-10: Reserved VLAN must not reach configuration.
def test_reserved_vlan_never_reaches_device():
    mock_apply = Mock()
    mock_verify = Mock()

    results = process(
        [{**GOOD, "vlan_id": 1}],
        mock_apply,
        mock_verify
    )

    assert results[0][1] == "rejected"
    assert "reserved" in results[0][2]

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-11: Invalid VLAN name.
def test_invalid_vlan_name_never_reaches_device():
    mock_apply = Mock()
    mock_verify = Mock()

    results = process(
        [{**GOOD, "name": "invalid name"}],
        mock_apply,
        mock_verify
    )

    assert results[0][1] == "rejected"
    assert "name" in results[0][2]

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-12: Protected management interface.
def test_protected_interface_never_reaches_device():
    req = {
        **INTERFACE,
        "interface": "GigabitEthernet0/0"
    }

    mock_apply = Mock()
    mock_verify = Mock()

    results = process([req], mock_apply, mock_verify)

    assert results[0][1] == "rejected"
    assert "protected" in results[0][2]

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-13: Custom protected interface.
def test_custom_protected_interface_is_rejected():
    mock_apply = Mock()
    mock_verify = Mock()

    results = process(
        [INTERFACE],
        mock_apply,
        mock_verify,
        protected=("Loopback100",)
    )

    assert results[0][1] == "rejected"
    assert "protected" in results[0][2]

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-14: Unsupported request type.
def test_unknown_request_type_is_rejected():
    mock_apply = Mock()
    mock_verify = Mock()

    results = process(
        [{"id": "REQ-006", "type": "router"}],
        mock_apply,
        mock_verify
    )

    assert results[0][1] == "rejected"
    assert "unknown request type" in results[0][2]

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-15: XML builder exception.
def test_builder_failure_does_not_stop_batch(monkeypatch):
    from provisioner.processor import BUILDERS

    original_builder = BUILDERS["vlan"]

    def mock_builder(req):
        if req["id"] == "REQ-001":
            raise RuntimeError("XML generation failed")
        return original_builder(req)

    monkeypatch.setitem(BUILDERS, "vlan", mock_builder)

    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    tickets = [
        GOOD,
        {**GOOD, "id": "REQ-002"}
    ]

    results = process(tickets, mock_apply, mock_verify)

    assert results[0] == (
        "REQ-001", "failed", "XML generation failed"
    )
    assert results[1][1] == "completed"

    mock_apply.assert_called_once()
    mock_verify.assert_called_once_with(tickets[1])


# PROC-16: Configuration failure skips verification.
def test_apply_failure_skips_verification():
    mock_apply = Mock(
        side_effect=RuntimeError("device rejected configuration")
    )
    mock_verify = Mock()

    results = process([GOOD], mock_apply, mock_verify)

    assert results[0] == (
        "REQ-001", "failed", "device rejected configuration"
    )

    mock_apply.assert_called_once()
    mock_verify.assert_not_called()


# PROC-17: Verification exception.
def test_verification_exception_does_not_stop_batch():
    mock_apply = Mock()
    mock_verify = Mock(
        side_effect=[
            RuntimeError("verification timeout"),
            True
        ]
    )

    tickets = [
        GOOD,
        {**GOOD, "id": "REQ-002"}
    ]

    results = process(tickets, mock_apply, mock_verify)

    assert results[0] == (
        "REQ-001", "failed", "verification timeout"
    )
    assert results[1][1] == "completed"

    assert mock_apply.call_count == 2
    assert mock_verify.call_count == 2


# PROC-18: Read-back mismatch.
def test_read_back_mismatch_does_not_stop_batch():
    mock_apply = Mock()
    mock_verify = Mock(side_effect=[False, True])

    tickets = [
        GOOD,
        {**GOOD, "id": "REQ-002"}
    ]

    results = process(tickets, mock_apply, mock_verify)

    assert results[0][1] == "failed"
    assert "read-back does not match" in results[0][2]
    assert results[1][1] == "completed"

    assert mock_apply.call_count == 2
    assert mock_verify.call_count == 2


# PROC-19: All requests are invalid.
def test_all_invalid_requests_are_rejected():
    tickets = [
        {**GOOD, "id": "REQ-001", "vlan_id": 0},
        {**GOOD, "id": "REQ-002", "name": None},
        None,
    ]

    mock_apply = Mock()
    mock_verify = Mock()

    results = process(tickets, mock_apply, mock_verify)

    assert len(results) == 3
    assert all(r[1] == "rejected" for r in results)

    mock_apply.assert_not_called()
    mock_verify.assert_not_called()


# PROC-20: Mixed VLAN and interface batch.
def test_mixed_vlan_and_interface_batch():
    tickets = [
        GOOD,
        INTERFACE,
        {**GOOD, "id": "REQ-005", "vlan_id": 1},
    ]

    mock_apply = Mock()
    mock_verify = Mock(return_value=True)

    results = process(tickets, mock_apply, mock_verify)

    assert [r[0] for r in results] == [
        "REQ-001", "REQ-004", "REQ-005"
    ]

    assert [r[1] for r in results] == [
        "completed", "completed", "rejected"
    ]

    assert mock_apply.call_count == 2
    assert mock_verify.call_count == 2