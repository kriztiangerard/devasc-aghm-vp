from unittest.mock import patch

import pytest
import requests

from provisioner import notifier


def test_summary_lists_every_result():
    text = notifier.format_summary([("A", "completed", "ok"), ("B", "failed", "no")])
    assert "A" in text and "B" in text


def test_webex_error_is_raised():
    with patch("provisioner.notifier.requests.post") as post:
        post.return_value.raise_for_status.side_effect = requests.HTTPError
        with pytest.raises(requests.HTTPError):
            notifier.send_summary("token", "room", "text")
