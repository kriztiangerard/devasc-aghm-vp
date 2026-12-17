"""Request validation (owner: Member 4). Returns a list of errors; empty means valid."""
import re


RESERVED_VLANS = {1, 1002, 1003, 1004, 1005}
NAME_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")
TICKET_ID_RE = re.compile(r"REQ-[0-9]{3,6}")
TICKET_ID_ERROR = (
    "ticket ID must match REQ- followed by 3 to 6 ASCII digits"
)
INTERFACE_RE = re.compile(r"(Loopback\d+|GigabitEthernet\d+(/\d+){0,2})")
DEFAULT_PROTECTED = ("GigabitEthernet0/0", "GigabitEthernet1")


def valid_ticket_id(ticket_id):
    """Return whether the ID matches the agreed ticket format."""
    return (
        isinstance(ticket_id, str)
        and TICKET_ID_RE.fullmatch(ticket_id) is not None
    )


def validate_ticket(req, protected=DEFAULT_PROTECTED):
    """Validate the ticket identifier and provisioning fields."""
    errors = validate(req, protected)

    if isinstance(req, dict):
        if not valid_ticket_id(req.get("id")):
            errors.insert(0, TICKET_ID_ERROR)

    return errors


def validate(req, protected=DEFAULT_PROTECTED):
    if not isinstance(req, dict):
        return ["request must be a dictionary"]

    errors = []

    if req.get("type") == "vlan":
        vlan_id = req.get("vlan_id")

        if type(vlan_id) is not int or not 1 <= vlan_id <= 4094:
            errors.append("VLAN ID must be a whole number from 1 to 4094")
        elif vlan_id in RESERVED_VLANS:
            errors.append(f"VLAN {vlan_id} is reserved")

        name = req.get("name")

        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            errors.append("name must be 1-32 letters, digits, _ or -")

    elif req.get("type") == "interface":
        name = req.get("interface")

        if not isinstance(name, str) or not INTERFACE_RE.fullmatch(name):
            errors.append("unsupported interface name")
        elif name in protected:
            errors.append(f"{name} is a protected management interface")

        description = req.get("description")

        if not isinstance(description, str) or not 1 <= len(description) <= 200:
            errors.append("description must be 1-200 characters")

        if not isinstance(req.get("enabled"), bool):
            errors.append("enabled must be true or false")

    else:
        errors.append("unknown request type")

    return errors