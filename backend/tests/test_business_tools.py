from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.tables import Base, Customer, Inventory, Product, Purchase, Sale, Supplier
from app.services.tools import business as t

BUSINESS_TABLES = [m.__table__ for m in (Supplier, Customer, Product, Inventory, Purchase, Sale)]


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=BUSINESS_TABLES)
    with Session(engine) as session:
        session.add_all([Supplier(id=1, name="Acme"), Customer(id=1, name="Walk-in")])
        session.add(Product(id=1, sku="WID-1", name="Widget", unit_cost=Decimal("12.50"), supplier_id=1))
        session.add(Inventory(product_id=1, opening_quantity=100, current_quantity=70))
        session.add(Purchase(product_id=1, supplier_id=1, quantity=50, unit_cost=Decimal("12.50"), purchased_on=date(2026, 1, 5)))
        session.add(Sale(product_id=1, customer_id=1, quantity=60, unit_price=Decimal("20.00"), sold_on=date(2026, 1, 9)))
        session.commit()
        yield session


def test_inventory_lookup(db):
    assert t.get_product_inventory(db, t.SkuArgs(sku="WID-1"))["current_quantity"] == 70


def test_inventory_value_uses_decimal(db):
    assert t.calculate_inventory_value(db, t.SkuArgs(sku="WID-1"))["inventory_value"] == "875.00"


def test_sales_total(db):
    assert t.calculate_sales_total(db, t.RangeArgs(sku="WID-1"))["sales_total"] == "1200.00"


def test_discrepancy(db):
    r = t.identify_inventory_discrepancy(db, t.SkuArgs(sku="WID-1"))
    assert r["expected_quantity"] == 90
    assert r["quantity_discrepancy"] == -20
    assert r["value_discrepancy"] == "-250.00"


def test_unknown_sku(db):
    with pytest.raises(t.ToolError):
        t.get_product_inventory(db, t.SkuArgs(sku="NOPE"))


def test_invalid_args():
    with pytest.raises(Exception):
        t.SkuArgs(sku="")
