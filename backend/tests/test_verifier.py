from app.services.agents.verifier import verify_numbers

EVIDENCE = ["{'current_quantity': 30, 'unit_cost': '12.50'}", "Minimum stock is at least 40 units; target stock level of 120 units."]


def test_derived_reorder_quantity_is_verified():
    r = verify_numbers("Stock is 30 [C5], minimum 40, so reorder 120 - 30 = 90 units.", EVIDENCE)
    assert r["all_verified"], r


def test_invented_number_is_flagged():
    r = verify_numbers("You must reorder 77 units.", EVIDENCE)
    assert r["unverified"] == [77.0]


def test_money_and_commas():
    assert verify_numbers("Value is $375.00 and 1,200 units sold.", ["375.00", "1200"])["all_verified"]


def test_list_markers_and_labels_ignored():
    assert verify_numbers("1. Stock is 30 [C12]\n2. Minimum is 40", EVIDENCE)["all_verified"]


def test_no_numbers():
    assert verify_numbers("Hello, I can help.", [])["checked"] == 0
