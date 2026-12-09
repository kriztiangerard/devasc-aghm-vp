"""US-04: Interface XML construction and NETCONF verification tests."""

import xml.etree.ElementTree as ET
from unittest.mock import Mock

import pytest

from provisioner.builder import (
    NC, IETF_IF, IANA_IF, build_interface
)
from provisioner.netconf_client import (
    apply, read_filter, matches, verify
)


REQ = {
    "id": "REQ-002",
    "type": "interface",
    "interface": "Loopback100",
    "description": "Provisioned by API",
    "enabled": True,
    "status": "pending",
}


def interface_reply(entries):
    data = ET.Element("data", {"xmlns": NC})
    interfaces = ET.SubElement(
        data, "interfaces", {"xmlns": IETF_IF}
    )

    for name, description, enabled in entries:
        entry = ET.SubElement(interfaces, "interface")
        ET.SubElement(entry, "name").text = name

        if description is not None:
            ET.SubElement(
                entry, "description"
            ).text = description

        if enabled is not None:
            ET.SubElement(
                entry, "enabled"
            ).text = str(enabled).lower()

    return ET.tostring(data, encoding="unicode")


def matching_reply(req=REQ):
    return interface_reply([
        (
            req["interface"],
            req["description"],
            req["enabled"],
        )
    ])


# XML builder tests

def test_interface_builder_namespaces():
    root = ET.fromstring(build_interface(REQ))

    assert root.tag == f"{{{NC}}}config"

    entry = root.find(
        f"{{{IETF_IF}}}interfaces/"
        f"{{{IETF_IF}}}interface"
    )

    assert entry is not None


def test_interface_builder_name_and_description():
    root = ET.fromstring(build_interface(REQ))

    assert root.findtext(
        f".//{{{IETF_IF}}}name"
    ) == REQ["interface"]

    assert root.findtext(
        f".//{{{IETF_IF}}}description"
    ) == REQ["description"]


@pytest.mark.parametrize("enabled", [True, False])
def test_interface_builder_enabled_state(enabled):
    req = {**REQ, "enabled": enabled}
    root = ET.fromstring(build_interface(req))

    assert root.findtext(
        f".//{{{IETF_IF}}}enabled"
    ) == str(enabled).lower()


@pytest.mark.parametrize(
    "name, expected_type",
    [
        ("Loopback100", "softwareLoopback"),
        ("GigabitEthernet1/0/1", "ethernetCsmacd"),
    ],
)
def test_interface_builder_type(name, expected_type):
    xml = build_interface({
        **REQ, "interface": name
    })

    root = ET.fromstring(xml)

    assert f'xmlns:ianaift="{IANA_IF}"' in xml

    assert root.findtext(
        f".//{{{IETF_IF}}}type"
    ) == f"ianaift:{expected_type}"


def test_interface_builder_escapes_description():
    description = 'Sales & Support <Lab> "A"'
    xml = build_interface({
        **REQ, "description": description
    })

    root = ET.fromstring(xml)

    assert "&amp;" in xml
    assert "&lt;" in xml

    assert root.findtext(
        f".//{{{IETF_IF}}}description"
    ) == description


# Subtree filter tests

def test_interface_filter_namespace_and_name():
    root = ET.fromstring(read_filter(REQ))

    assert root.tag == f"{{{IETF_IF}}}interfaces"

    assert root.findtext(
        f"{{{IETF_IF}}}interface/"
        f"{{{IETF_IF}}}name"
    ) == REQ["interface"]


def test_interface_filter_escapes_special_characters():
    req = {**REQ, "interface": "Test<A>&B"}
    xml = read_filter(req)
    root = ET.fromstring(xml)

    assert "&amp;" in xml
    assert "&lt;" in xml

    assert root.findtext(
        f".//{{{IETF_IF}}}name"
    ) == req["interface"]


def test_filter_rejects_unsupported_request_type():
    with pytest.raises(
        ValueError, match="Unsupported request type"
    ):
        read_filter({"type": "unknown"})


# Read-back verification tests

@pytest.mark.parametrize("enabled", [True, False])
def test_interface_read_back_exact_match(enabled):
    req = {**REQ, "enabled": enabled}

    assert matches(req, matching_reply(req))


def test_interface_read_back_multiple_entries():
    reply = interface_reply([
        ("GigabitEthernet0/0", "Management", True),
        ("GigabitEthernet1/0/1", "Office", False),
        ("Loopback100", "Provisioned by API", True),
    ])

    assert matches(REQ, reply)


def test_interface_read_back_wrong_name():
    reply = interface_reply([
        ("Loopback200", "Provisioned by API", True)
    ])

    assert not matches(REQ, reply)


def test_interface_read_back_wrong_description():
    reply = interface_reply([
        ("Loopback100", "Wrong description", True)
    ])

    assert not matches(REQ, reply)


@pytest.mark.parametrize(
    "requested, returned",
    [(True, False), (False, True)],
)
def test_interface_read_back_wrong_enabled_state(
    requested, returned
):
    req = {**REQ, "enabled": requested}

    reply = interface_reply([
        ("Loopback100", "Provisioned by API", returned)
    ])

    assert not matches(req, reply)


def test_interface_read_back_missing_description():
    reply = interface_reply([
        ("Loopback100", None, True)
    ])

    assert not matches(REQ, reply)


def test_interface_read_back_missing_entry():
    assert not matches(REQ, interface_reply([]))


def test_interface_read_back_empty_data():
    assert not matches(REQ, f'<data xmlns="{NC}"/>')


def test_interface_read_back_does_not_mix_entries():
    reply = interface_reply([
        ("Loopback100", "Wrong description", False),
        ("Loopback200", "Provisioned by API", True),
    ])

    assert not matches(REQ, reply)


def test_interface_read_back_wrong_namespace():
    reply = matching_reply().replace(
        IETF_IF, "urn:incorrect:interfaces"
    )

    assert not matches(REQ, reply)


def test_interface_read_back_default_enabled_true():
    reply = interface_reply([
        ("Loopback100", "Provisioned by API", None)
    ])

    assert matches(REQ, reply)


def test_interface_read_back_default_not_disabled():
    req = {**REQ, "enabled": False}

    reply = interface_reply([
        ("Loopback100", "Provisioned by API", None)
    ])

    assert not matches(req, reply)


def test_interface_read_back_malformed_xml():
    with pytest.raises(ET.ParseError):
        matches(REQ, "<data>")


def test_matches_rejects_unsupported_request_type():
    with pytest.raises(
        ValueError, match="Unsupported request type"
    ):
        matches({"type": "unknown"}, matching_reply())


# Mocked NETCONF integration tests

def test_apply_interface_configuration():
    session = Mock()
    session.edit_config.return_value.ok = True

    xml = build_interface(REQ)
    apply(session, xml)

    session.edit_config.assert_called_once_with(
        target="running",
        config=xml,
    )


@pytest.mark.parametrize("enabled", [True, False])
def test_verify_interface_configuration(enabled):
    req = {**REQ, "enabled": enabled}
    session = Mock()

    session.get_config.return_value.data_xml = (
        matching_reply(req)
    )

    assert verify(session, req)

    session.get_config.assert_called_once_with(
        source="running",
        filter=("subtree", read_filter(req)),
    )


def test_verify_interface_mismatched_configuration():
    session = Mock()

    session.get_config.return_value.data_xml = (
        interface_reply([
            ("Loopback100", "Wrong description", True)
        ])
    )

    assert not verify(session, REQ)


def test_verify_interface_read_back_failure():
    session = Mock()

    session.get_config.side_effect = RuntimeError(
        "Read failed"
    )

    with pytest.raises(RuntimeError, match="Read failed"):
        verify(session, REQ)
