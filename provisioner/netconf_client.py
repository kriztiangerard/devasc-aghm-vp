"""NETCONF connection, apply and read-back (owner: Member 2)."""
import xml.etree.ElementTree as ET

from .builder import IETF_IF, NATIVE, VLAN


def connect(env):
    from ncclient import manager  # imported here so unit tests need no device library
    return manager.connect(host=env["DEVICE_HOST"], port=830,
                           username=env["DEVICE_USER"], password=env["DEVICE_PASS"],
                           hostkey_verify=False,  # lab only
                           device_params={"name": "iosxe"},
                           allow_agent=False,
                           look_for_keys=False, timeout=30)


def apply(session, xml):
    reply = session.edit_config(target="running", config=xml)
    if not reply.ok:
        raise RuntimeError("NETCONF edit-config did not return OK")


def read_filter(req):
    if req["type"] == "vlan":
        native = ET.Element("native", {"xmlns": NATIVE})
        vlan = ET.SubElement(native, "vlan")
        entry = ET.SubElement(vlan, "vlan-list", {"xmlns": VLAN})
        ET.SubElement(entry, "id").text = str(int(req["vlan_id"]))
        return ET.tostring(native, encoding="unicode")
    # req has already passed validation, so the interface name is safe to insert
    return (f'<interfaces xmlns="{IETF_IF}"><interface>'
            f'<name>{req["interface"]}</name></interface></interfaces>')


def matches(req, reply_xml):
    """True if the configuration read from the device matches the request."""
    root = ET.fromstring(reply_xml)

    if req["type"] == "vlan":
        path = (
            f".//{{{NATIVE}}}native/"
            f"{{{NATIVE}}}vlan/"
            f"{{{VLAN}}}vlan-list"
        )

        for entry in root.findall(path):
            vlan_id = entry.findtext(f"{{{VLAN}}}id")
            name = entry.findtext(f"{{{VLAN}}}name")

            if vlan_id == str(req["vlan_id"]):
                return name == req["name"]

        return False

    values = {}
    for element in root.iter():
        values.setdefault(element.tag.split("}")[-1], element.text)
    return (values.get("name") == req["interface"]
            and values.get("description") == req["description"]
            and values.get("enabled", "true") == str(req["enabled"]).lower())


def verify(session, req):
    reply = session.get_config(source="running", filter=("subtree", read_filter(req)))
    return matches(req, reply.data_xml)
