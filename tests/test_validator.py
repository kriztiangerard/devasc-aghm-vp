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


# US-02: Regression tests for invalid VLAN name data types.
@pytest.mark.parametrize("name", [12345, None, True])
def test_non_string_vlan_name_is_rejected(name):
    req = {**VLAN, "name": name}
    errors = validate(req)
    assert errors, "Non-string VLAN names must be rejected"


# US-02: Regression tests for malformed request objects.
@pytest.mark.parametrize("req", [None, "invalid", []])
def test_malformed_request_is_rejected(req):
    errors = validate(req)
    assert errors, "Malformed requests must return validation errors"



# US-02: Additional VLAN boundary and validation tests.
@pytest.mark.parametrize("vlan_id", [2, 4094])
def test_valid_vlan_boundaries(vlan_id):
    assert validate({**VLAN, "vlan_id": vlan_id}) == []


@pytest.mark.parametrize("vlan_id", [-1, 110.5])
def test_additional_invalid_vlan_ids(vlan_id):
    assert validate({**VLAN, "vlan_id": vlan_id})


@pytest.mark.parametrize("vlan_id", [1003, 1004])
def test_additional_reserved_vlans(vlan_id):
    errors = validate({**VLAN, "vlan_id": vlan_id})
    assert any("reserved" in error for error in errors)


def test_maximum_valid_vlan_name_length():
    assert validate({**VLAN, "name": "A" * 32}) == []


def test_missing_vlan_name():
    req = {key: value for key, value in VLAN.items()
           if key != "name"}
    assert validate(req)


# US-02: Interface request test data.
INTERFACE = {
    "type": "interface",
    "interface": "Loopback100",
    "description": "Provisioned by API",
    "enabled": True,
}


# Valid interface requests.
@pytest.mark.parametrize(
    "interface",
    ["Loopback100", "GigabitEthernet1/0/2"]
)
def test_valid_interface(interface):
    assert validate({
        **INTERFACE,
        "interface": interface
    }) == []


def test_disabled_interface_is_valid():
    assert validate({
        **INTERFACE,
        "enabled": False
    }) == []


# Invalid interface names.
@pytest.mark.parametrize("interface", ["invalid", None, 123])
def test_invalid_interface_name(interface):
    errors = validate({
        **INTERFACE,
        "interface": interface
    })
    assert any("unsupported interface" in error
               for error in errors)


# Default and configurable management protection.
def test_second_default_protected_interface():
    errors = validate({
        **INTERFACE,
        "interface": "GigabitEthernet1"
    })
    assert any("protected" in error for error in errors)


def test_custom_protected_interface():
    req = {
        **INTERFACE,
        "interface": "GigabitEthernet1/0/2"
    }

    errors = validate(
        req,
        protected=("GigabitEthernet1/0/2",)
    )

    assert any("protected" in error for error in errors)


# Interface description validation.
@pytest.mark.parametrize(
    "description",
    ["", "A" * 201, 123]
)
def test_invalid_interface_description(description):
    errors = validate({
        **INTERFACE,
        "description": description
    })
    assert any("description" in error for error in errors)


def test_missing_interface_description():
    req = INTERFACE.copy()
    del req["description"]

    assert validate(req)


# Interface enabled-state validation.
@pytest.mark.parametrize("enabled", ["true", 1, None])
def test_invalid_enabled_state(enabled):
    errors = validate({
        **INTERFACE,
        "enabled": enabled
    })
    assert any("enabled" in error for error in errors)


def test_missing_enabled_state():
    req = INTERFACE.copy()
    del req["enabled"]

    assert validate(req)


# Unknown and missing request types.
@pytest.mark.parametrize("req", [{"type": "router"}, {}])
def test_invalid_request_type(req):
    errors = validate(req)
    assert "unknown request type" in errors


# Verify that multiple validation errors are reported.
def test_multiple_validation_errors():
    req = {
        "type": "vlan",
        "vlan_id": 0,
        "name": "invalid name"
    }

    errors = validate(req)

    assert len(errors) == 2
    assert any("VLAN ID" in error for error in errors)
    assert any("name" in error for error in errors)