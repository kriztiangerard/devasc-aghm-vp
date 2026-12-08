"""NETCONF XML payloads (owner: Member 2). ElementTree escapes special characters."""
import xml.etree.ElementTree as ET

NC = "urn:ietf:params:xml:ns:netconf:base:1.0"
NATIVE = "http://cisco.com/ns/yang/Cisco-IOS-XE-native"
VLAN = "http://cisco.com/ns/yang/Cisco-IOS-XE-vlan"
IETF_IF = "urn:ietf:params:xml:ns:yang:ietf-interfaces"
IANA_IF = "urn:ietf:params:xml:ns:yang:iana-if-type"


def build_vlan(req):
    config = ET.Element("config", {"xmlns": NC})
    native = ET.SubElement(config, "native", {"xmlns": NATIVE})
    vlan = ET.SubElement(native, "vlan")
    entry = ET.SubElement(vlan, "vlan-list", {"xmlns": VLAN})
    ET.SubElement(entry, "id").text = str(req["vlan_id"])
    ET.SubElement(entry, "name").text = req["name"]
    return ET.tostring(config, encoding="unicode")


def build_interface(req):
    config = ET.Element("config", {"xmlns": NC})
    interfaces = ET.SubElement(config, "interfaces", {"xmlns": IETF_IF})
    entry = ET.SubElement(interfaces, "interface")
    ET.SubElement(entry, "name").text = req["interface"]
    ET.SubElement(entry, "description").text = req["description"]
    kind = "softwareLoopback" if req["interface"].startswith("Loopback") else "ethernetCsmacd"
    ET.SubElement(entry, "type", {"xmlns:ianaift": IANA_IF}).text = f"ianaift:{kind}"
    ET.SubElement(entry, "enabled").text = "true" if req["enabled"] else "false"
    return ET.tostring(config, encoding="unicode")


BUILDERS = {"vlan": build_vlan, "interface": build_interface}
