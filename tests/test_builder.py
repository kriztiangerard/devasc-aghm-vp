import xml.etree.ElementTree as ET

from provisioner.builder import build_interface, build_vlan
from provisioner.netconf_client import matches

IFACE = {"type": "interface", "interface": "Loopback100",
         "description": "A & <B>", "enabled": False}


def test_special_characters_are_escaped():
    root = ET.fromstring(build_interface(IFACE))
    assert any(e.text == "A & <B>" for e in root.iter())


def test_read_back_matches():
    req = {"type": "vlan", "vlan_id": 110, "name": "SALES"}
    assert matches(req, build_vlan(req))
    assert not matches({**req, "name": "OTHER"}, build_vlan(req))


def test_interface_read_back_matches():
    assert matches(IFACE, build_interface(IFACE))
    assert not matches({**IFACE, "enabled": True}, build_interface(IFACE))
