import pytest

from provisioner.validator import validate

VLAN = {"type": "vlan", "vlan_id": 110, "name": "SALES"}


def test_valid_vlan():
    assert validate(VLAN) == []


@pytest.mark.parametrize("vlan_id", [0, 1, 1002, 1005, 4095, "110", True])
def test_bad_vlan_id(vlan_id):
    assert validate({**VLAN, "vlan_id": vlan_id})


@pytest.mark.parametrize("name", ["", "has space", "a<b", "x" * 33])
def test_bad_name(name):
    assert validate({**VLAN, "name": name})


def test_management_interface_protected():
    req = {"type": "interface", "interface": "GigabitEthernet0/0",
           "description": "x", "enabled": False}
    assert "protected" in validate(req)[0]
