"""Typed, parameterized business-data tools. No arbitrary SQL is exposed.

Business rules (documented in README):
  inventory value      = current_quantity x product.unit_cost
  expected quantity    = opening_quantity + sum(purchases) - sum(sales)
  quantity discrepancy = current_quantity - expected quantity
  value discrepancy    = quantity discrepancy x product.unit_cost
"""
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.tables import Inventory, Product, Purchase, Sale


class ToolError(Exception):
    """Raised for expected failures such as an unknown SKU."""


class SkuArgs(BaseModel):
    sku: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9._-]+$")


class RangeArgs(SkuArgs):
    start: date | None = None
    end: date | None = None


def _product(db: Session, sku: str) -> Product:
    product = db.scalar(select(Product).where(Product.sku == sku))
    if product is None:
        raise ToolError(f"No product with SKU '{sku}'")
    return product


def _inventory(db: Session, product: Product) -> Inventory:
    inv = db.get(Inventory, product.id)
    if inv is None:
        raise ToolError(f"No inventory record for SKU '{product.sku}'")
    return inv


def get_product_inventory(db: Session, args: SkuArgs) -> dict:
    p = _product(db, args.sku)
    inv = _inventory(db, p)
    return {
        "sku": p.sku,
        "name": p.name,
        "current_quantity": inv.current_quantity,
        "opening_quantity": inv.opening_quantity,
        "unit_cost": str(p.unit_cost),
    }


def _dated(query, column, args: RangeArgs):
    if args.start:
        query = query.where(column >= args.start)
    if args.end:
        query = query.where(column <= args.end)
    return query


def get_purchase_history(db: Session, args: RangeArgs) -> dict:
    p = _product(db, args.sku)
    q = _dated(select(Purchase).where(Purchase.product_id == p.id), Purchase.purchased_on, args)
    rows = db.scalars(q.order_by(Purchase.purchased_on)).all()
    return {
        "sku": p.sku,
        "total_quantity": sum(r.quantity for r in rows),
        "total_cost": str(sum((r.unit_cost * r.quantity for r in rows), Decimal("0.00"))),
        "records": [
            {"id": r.id, "date": r.purchased_on.isoformat(), "quantity": r.quantity, "unit_cost": str(r.unit_cost)}
            for r in rows
        ],
    }


def get_sales_history(db: Session, args: RangeArgs) -> dict:
    p = _product(db, args.sku)
    q = _dated(select(Sale).where(Sale.product_id == p.id), Sale.sold_on, args)
    rows = db.scalars(q.order_by(Sale.sold_on)).all()
    return {
        "sku": p.sku,
        "total_quantity": sum(r.quantity for r in rows),
        "records": [
            {"id": r.id, "date": r.sold_on.isoformat(), "quantity": r.quantity, "unit_price": str(r.unit_price)}
            for r in rows
        ],
    }


def calculate_inventory_value(db: Session, args: SkuArgs) -> dict:
    p = _product(db, args.sku)
    inv = _inventory(db, p)
    value = Decimal(inv.current_quantity) * p.unit_cost
    return {
        "sku": p.sku,
        "formula": "current_quantity x unit_cost",
        "current_quantity": inv.current_quantity,
        "unit_cost": str(p.unit_cost),
        "inventory_value": str(value),
    }


def calculate_sales_total(db: Session, args: RangeArgs) -> dict:
    p = _product(db, args.sku)
    q = _dated(
        select(func.coalesce(func.sum(Sale.quantity * Sale.unit_price), 0)).where(Sale.product_id == p.id),
        Sale.sold_on,
        args,
    )
    total = Decimal(db.scalar(q)).quantize(Decimal("0.01"))
    return {"sku": p.sku, "formula": "sum(quantity x unit_price)", "sales_total": str(total)}


def identify_inventory_discrepancy(db: Session, args: SkuArgs) -> dict:
    p = _product(db, args.sku)
    inv = _inventory(db, p)
    bought = db.scalar(select(func.coalesce(func.sum(Purchase.quantity), 0)).where(Purchase.product_id == p.id))
    sold = db.scalar(select(func.coalesce(func.sum(Sale.quantity), 0)).where(Sale.product_id == p.id))
    expected = inv.opening_quantity + int(bought) - int(sold)
    diff = inv.current_quantity - expected
    return {
        "sku": p.sku,
        "formula": "expected = opening + purchased - sold",
        "opening_quantity": inv.opening_quantity,
        "purchased_quantity": int(bought),
        "sold_quantity": int(sold),
        "expected_quantity": expected,
        "recorded_quantity": inv.current_quantity,
        "quantity_discrepancy": diff,
        "value_discrepancy": str(Decimal(diff) * p.unit_cost),
        "has_discrepancy": diff != 0,
    }
