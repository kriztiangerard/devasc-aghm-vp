from provisioner.processor import process

GOOD = {"id": "A", "type": "vlan", "vlan_id": 110, "name": "SALES"}


def test_one_failure_does_not_stop_the_batch():
    def apply(xml):
        if "BOOM" in xml:
            raise RuntimeError("device said no")

    tickets = [{**GOOD, "id": "A", "name": "BOOM"},
               {**GOOD, "id": "B", "vlan_id": 1},
               {**GOOD, "id": "C"}]
    results = process(tickets, apply, lambda req: True)
    assert [r[1] for r in results] == ["failed", "rejected", "completed"]


def test_failed_read_back_is_failed():
    assert process([GOOD], lambda xml: None, lambda req: False)[0][1] == "failed"
