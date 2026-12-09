from unittest.mock import patch

import pytest
import requests

from provisioner import notifier


# Original notifier tests.
def test_summary_lists_every_result():
    text = notifier.format_summary([
        ("A", "completed", "ok"),
        ("B", "failed", "no")
    ])

    assert "A" in text and "B" in text


def test_webex_error_is_raised():
    with patch("provisioner.notifier.requests.post") as post:
        post.return_value.raise_for_status.side_effect = (
            requests.HTTPError
        )

        with pytest.raises(requests.HTTPError):
            notifier.send_summary("token", "room", "text")


# US-07: Defensive formatting regression tests.

# NOTIF-03 and NOTIF-04:
# Missing and empty failure details.
@pytest.mark.parametrize("detail", [None, ""])
def test_missing_detail_has_fallback(detail):
    text = notifier.format_summary([
        ("REQ-001", "failed", detail)
    ])

    assert "REQ-001" in text
    assert "**failed**" in text
    assert "No details provided" in text


# NOTIF-05: Whitespace-only failure detail.
def test_whitespace_detail_has_fallback():
    text = notifier.format_summary([
        ("REQ-002", "failed", "   ")
    ])

    assert "No details provided" in text


# NOTIF-06: Multiline detail remains on one line.
def test_multiline_detail_is_normalized():
    text = notifier.format_summary([
        (
            "REQ-003",
            "failed",
            "First line\nSecond line\r\nThird line"
        )
    ])

    ticket_lines = text.splitlines()[2:]

    assert len(ticket_lines) == 1
    assert (
        "First line Second line Third line"
        in ticket_lines[0]
    )


# NOTIF-07: Markdown characters are escaped.
def test_markdown_characters_are_escaped():
    text = notifier.format_summary([
        ("REQ-004", "failed", "**Unexpected bold text**")
    ])

    assert "**failed**" in text
    assert r"\*\*Unexpected bold text\*\*" in text
    assert "**Unexpected bold text**" not in text

# US-07: Expanded notifier test coverage.

# NOTIF-08: Empty batch notification.
def test_empty_batch_summary():
    text = notifier.format_summary([])

    assert text == (
        "**Provisioning run:** no pending requests."
    )


# NOTIF-09: Single successful request.
def test_single_completed_request_summary():
    text = notifier.format_summary([
        ("REQ-001", "completed", "applied and verified")
    ])

    assert text == (
        "**Provisioning run**\n\n"
        "- REQ-001: **completed** (applied and verified)"
    )


# NOTIF-10: All three processing statuses.
def test_mixed_batch_includes_all_statuses_and_details():
    results = [
        ("REQ-001", "completed", "applied and verified"),
        ("REQ-002", "rejected", "VLAN 1002 is reserved"),
        ("REQ-003", "failed", "verification timeout"),
    ]

    text = notifier.format_summary(results)

    assert "- REQ-001: **completed** (applied and verified)" in text
    assert "- REQ-002: **rejected** (VLAN 1002 is reserved)" in text
    assert "- REQ-003: **failed** (verification timeout)" in text

    assert len(text.splitlines()[2:]) == 3


# NOTIF-11: Preserve original ticket order.
def test_summary_preserves_ticket_order():
    results = [
        ("REQ-003", "completed", "ok"),
        ("REQ-001", "rejected", "invalid"),
        ("REQ-002", "failed", "timeout"),
    ]

    text = notifier.format_summary(results)

    assert (
        text.index("REQ-003")
        < text.index("REQ-001")
        < text.index("REQ-002")
    )


# NOTIF-12: Long detail is truncated.
def test_long_detail_is_truncated():
    detail = "X" * 300

    text = notifier.format_summary([
        ("REQ-001", "failed", detail)
    ])

    assert f"({'X' * 200})" in text
    assert "X" * 201 not in text


# NOTIF-13: Preserve exact detail boundary.
def test_detail_at_maximum_length_is_preserved():
    detail = "Y" * 200

    text = notifier.format_summary([
        ("REQ-001", "failed", detail)
    ])

    assert f"({detail})" in text


# NOTIF-14: Compatibility with US-05 reporting.
def test_unknown_ticket_identifier_is_included():
    text = notifier.format_summary([
        (
            "unknown",
            "rejected",
            "request must be a dictionary"
        )
    ])

    assert (
        "- unknown: **rejected** "
        "(request must be a dictionary)"
    ) in text


# NOTIF-15: Defensive handling of numeric details.
def test_numeric_detail_is_formatted_as_text():
    text = notifier.format_summary([
        ("REQ-001", "failed", 404)
    ])

    assert "- REQ-001: **failed** (404)" in text


# NOTIF-16: Large batch formatting.
def test_large_batch_includes_every_ticket():
    results = [
        (
            f"REQ-{i:03}",
            "completed",
            "applied and verified"
        )
        for i in range(1, 101)
    ]

    text = notifier.format_summary(results)

    assert len(text.splitlines()[2:]) == 100

    for ticket_id, status, detail in results:
        assert (
            f"- {ticket_id}: **{status}** ({detail})"
        ) in text


# NOTIF-17: Escape special characters in ticket IDs.
def test_special_characters_in_ticket_id_are_escaped():
    text = notifier.format_summary([
        ("REQ_[001]", "completed", "ok")
    ])

    assert r"REQ\_\[001\]" in text
    assert "**completed**" in text


# NOTIF-18: Verify HTTP request configuration.
def test_webex_http_request_configuration():
    with patch("provisioner.notifier.requests.post") as post:

        notifier.send_summary(
            "mock-token",
            "mock-room",
            "Test summary"
        )

        post.assert_called_once_with(
            "https://webexapis.com/v1/messages",
            headers={
                "Authorization": "Bearer mock-token"
            },
            json={
                "roomId": "mock-room",
                "markdown": "Test summary"
            },
            timeout=10
        )

        post.return_value.raise_for_status.assert_called_once()


# NOTIF-19: Send consolidated summary with one POST.
def test_mixed_batch_summary_is_sent_once():
    results = [
        ("REQ-001", "completed", "ok"),
        ("REQ-002", "rejected", "invalid VLAN"),
        ("REQ-003", "failed", "timeout"),
    ]

    text = notifier.format_summary(results)

    with patch("provisioner.notifier.requests.post") as post:

        notifier.send_summary(
            "mock-token",
            "mock-room",
            text
        )

        assert post.call_count == 1

        payload = post.call_args.kwargs["json"]

        assert payload["markdown"] == text
        assert "REQ-001" in payload["markdown"]
        assert "REQ-002" in payload["markdown"]
        assert "REQ-003" in payload["markdown"]


# NOTIF-20: Timeout propagation.
def test_webex_timeout_is_propagated():
    with patch("provisioner.notifier.requests.post") as post:

        post.side_effect = requests.Timeout(
            "Simulated timeout"
        )

        with pytest.raises(
            requests.Timeout,
            match="Simulated timeout"
        ):
            notifier.send_summary(
                "mock-token",
                "mock-room",
                "Test"
            )

        post.assert_called_once()


# NOTIF-21: Connection error propagation.
def test_webex_connection_error_is_propagated():
    with patch("provisioner.notifier.requests.post") as post:

        post.side_effect = requests.ConnectionError(
            "Simulated connection failure"
        )

        with pytest.raises(
            requests.ConnectionError,
            match="Simulated connection failure"
        ):
            notifier.send_summary(
                "mock-token",
                "mock-room",
                "Test"
            )

        post.assert_called_once()


# NOTIF-22: HTTP error reason is preserved.
def test_webex_http_error_reason_is_preserved():
    with patch("provisioner.notifier.requests.post") as post:

        post.return_value.raise_for_status.side_effect = (
            requests.HTTPError(
                "Simulated 401 Unauthorized"
            )
        )

        with pytest.raises(
            requests.HTTPError,
            match="401 Unauthorized"
        ):
            notifier.send_summary(
                "mock-token",
                "mock-room",
                "Test"
            )

        post.assert_called_once()
        post.return_value.raise_for_status.assert_called_once()