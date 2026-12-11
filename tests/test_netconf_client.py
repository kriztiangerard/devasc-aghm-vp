"""US-03: VLAN provisioning and shared NETCONF client tests."""

import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch

import pytest

from provisioner.builder import NC, NATIVE, VLAN, build_vlan
from provisioner.netconf_client import (
    connect, apply, read_filter, matches, verify
)


REQ = {
    "id": "REQ-001",
    "type": "vlan",
    "vlan_id": 110,
    "name": "SALES",
    "status": "pending",
}


def vlan_reply(entries):
    data = ET.Element("data", {"xmlns": NC})
    native = ET.SubElement(data, "native", {"xmlns": NATIVE})
    vlan = ET.SubElement(native, "vlan")

    for vlan_id, name in entries:
        entry = ET.SubElement(vlan, "vlan-list", {"xmlns": VLAN})
        ET.SubElement(entry, "id").text = str(vlan_id)

        if name is not None:
            ET.SubElement(entry, "name").text = name

    return ET.tostring(data, encoding="unicode")


def test_vlan_builder_namespaces_and_values():
    root = ET.fromstring(build_vlan(REQ))

    assert root.tag == f"{{{NC}}}config"

    entry = root.find(
        f"{{{NATIVE}}}native/"
        f"{{{NATIVE}}}vlan/"
        f"{{{VLAN}}}vlan-list"
    )

    assert entry is not None
    assert entry.findtext(f"{{{VLAN}}}id") == "110"
    assert entry.findtext(f"{{{VLAN}}}name") == "SALES"


def test_vlan_builder_escapes_special_characters():
    req = {**REQ, "name": "A & <B>"}
    xml = build_vlan(req)
    root = ET.fromstring(xml)

    assert "&amp;" in xml
    assert "&lt;" in xml
    assert root.findtext(f".//{{{VLAN}}}name") == req["name"]


@pytest.mark.parametrize("vlan_id", [2, 1001, 1006, 4094])
def test_vlan_builder_boundary_values(vlan_id):
    root = ET.fromstring(build_vlan({**REQ, "vlan_id": vlan_id}))
    assert root.findtext(f".//{{{VLAN}}}id") == str(vlan_id)


def test_vlan_filter_namespaces_and_id():
    root = ET.fromstring(read_filter(REQ))

    assert root.tag == f"{{{NATIVE}}}native"

    entry = root.find(
        f"{{{NATIVE}}}vlan/{{{VLAN}}}vlan-list"
    )

    assert entry is not None
    assert entry.findtext(f"{{{VLAN}}}id") == "110"


def test_vlan_read_back_exact_match():
    assert matches(REQ, vlan_reply([(110, "SALES")]))


def test_vlan_read_back_multiple_entries():
    reply = vlan_reply([
        (10, "USUARIOS"),
        (20, "DOCENTES"),
        (110, "SALES"),
        (200, "TESTING"),
    ])

    assert matches(REQ, reply)


def test_vlan_read_back_wrong_name():
    assert not matches(REQ, vlan_reply([(110, "MARKETING")]))


def test_vlan_read_back_wrong_id():
    assert not matches(REQ, vlan_reply([(120, "SALES")]))


def test_vlan_read_back_missing_entry():
    assert not matches(REQ, vlan_reply([]))


def test_vlan_read_back_missing_name():
    assert not matches(REQ, vlan_reply([(110, None)]))


def test_vlan_read_back_empty_data():
    assert not matches(REQ, f'<data xmlns="{NC}"/>')


def test_vlan_read_back_does_not_mix_entries():
    reply = vlan_reply([
        (110, "MARKETING"),
        (120, "SALES"),
    ])

    assert not matches(REQ, reply)


def test_vlan_read_back_rejects_wrong_namespace():
    reply = vlan_reply([(110, "SALES")])
    reply = reply.replace(VLAN, "urn:incorrect:vlan")

    assert not matches(REQ, reply)


def test_vlan_read_back_malformed_xml():
    with pytest.raises(ET.ParseError):
        matches(REQ, "<data>")


@patch("ncclient.manager.connect")
def test_netconf_connection_parameters(mock_connect):
    env = {
        "DEVICE_HOST": "192.0.2.10",
        "DEVICE_USER": "test-user",
        "DEVICE_PASS": "dummy-test-password",
    }

    result = connect(env)

    mock_connect.assert_called_once_with(
        host="192.0.2.10",
        port=830,
        username="test-user",
        password="dummy-test-password",
        hostkey_verify=False,
        device_params={"name": "iosxe"},
        allow_agent=False,
        look_for_keys=False,
        timeout=30,
    )

    assert result is mock_connect.return_value


@patch("ncclient.manager.connect")
def test_netconf_connection_failure(mock_connect):
    mock_connect.side_effect = RuntimeError("Connection failed")

    with pytest.raises(RuntimeError, match="Connection failed"):
        connect({
            "DEVICE_HOST": "192.0.2.10",
            "DEVICE_USER": "test-user",
            "DEVICE_PASS": "dummy-test-password",
        })


def test_apply_success():
    session = Mock()
    session.edit_config.return_value.ok = True

    xml = build_vlan(REQ)

    apply(session, xml)

    session.edit_config.assert_called_once_with(
        target="running",
        config=xml,
    )


def test_apply_unsuccessful_reply():
    session = Mock()
    session.edit_config.return_value.ok = False

    with pytest.raises(RuntimeError, match="did not return OK"):
        apply(session, build_vlan(REQ))


def test_apply_rpc_failure():
    session = Mock()
    session.edit_config.side_effect = RuntimeError("RPC failed")

    with pytest.raises(RuntimeError, match="RPC failed"):
        apply(session, build_vlan(REQ))


def test_verify_matching_configuration():
    session = Mock()
    session.get_config.return_value.data_xml = vlan_reply([
        (110, "SALES")
    ])

    assert verify(session, REQ)

    session.get_config.assert_called_once_with(
        source="running",
        filter=("subtree", read_filter(REQ)),
    )


def test_verify_mismatched_configuration():
    session = Mock()
    session.get_config.return_value.data_xml = vlan_reply([
        (110, "OTHER")
    ])

    assert not verify(session, REQ)


def test_verify_read_back_failure():
    session = Mock()
    session.get_config.side_effect = RuntimeError("Read failed")

    with pytest.raises(RuntimeError, match="Read failed"):
        verify(session, REQ)
