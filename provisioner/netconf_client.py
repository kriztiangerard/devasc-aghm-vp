"""NETCONF connection, apply and read-back (owner: Member 2)."""
import xml.etree.ElementTree as ET

from .builder import IETF_IF, NATIVE, VLAN


def connect(env):
    from ncclient import manager  # imported here so unit tests need no device library
    return manager.connect(host=env["DEVICE_HOST"], port=830,
                           username=env["DEVICE_USER"], password=env["DEVICE_PASS"],
                           hostkey_verify=False,  # lab only
                           device_params={"name": "iosxe"}, timeout=30)


def apply(session, xml):
    session.edit_config(target="running", config=xml)


def read_filter(req):
    if req["type"] == "vlan":
        return (f'<native xmlns="{NATIVE}"><vlan><vlan-list xmlns="{VLAN}">'
                f'<id>{int(req["vlan_id"])}</id></vlan-list></vlan></native>')
    # req has already passed validation, so the interface name is safe to insert
    return (f'<interfaces xmlns="{IETF_IF}"><interface>'
            f'<name>{req["interface"]}</name></interface></interfaces>')


def matches(req, reply_xml):
    """True if the configuration read from the device matches the request."""
    values = {}
    for element in ET.fromstring(reply_xml).iter():
        values.setdefault(element.tag.split("}")[-1], element.text)
    if req["type"] == "vlan":
        return values.get("id") == str(req["vlan_id"]) and values.get("name") == req["name"]
    return (values.get("name") == req["interface"]
            and values.get("description") == req["description"]
            and values.get("enabled", "true") == str(req["enabled"]).lower())


def verify(session, req):
    reply = session.get_config(source="running", filter=("subtree", read_filter(req)))
    return matches(req, reply.data_xml)
