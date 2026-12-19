"""Synthetic DEMONSTRATION data. Not real business records. Safe to run repeatedly."""
from datetime import date
from decimal import Decimal

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.tables import Customer, Inventory, Product, Purchase, Sale, Supplier

PRODUCTS = [  # sku, name, unit_cost, opening, current, purchases, sales
    ("WID-100", "Steel Widget", "12.50", 100, 30, [(50, "12.50", date(2026, 1, 5))], [(120, "20.00", date(2026, 1, 20))]),
    ("BOL-200", "Hex Bolt Pack", "3.20", 200, 330, [(150, "3.20", date(2026, 1, 8))], [(20, "5.00", date(2026, 1, 25))]),
    ("CAB-300", "USB-C Cable", "4.75", 60, 25, [(40, "4.75", date(2026, 2, 2))], [(75, "9.99", date(2026, 2, 14))]),
    ("PAD-400", "Foam Pad", "1.10", 500, 380, [], [(90, "2.50", date(2026, 2, 20))]),
]


def seed(db: Session) -> None:
    for model in (Sale, Purchase, Inventory, Product, Customer, Supplier):
        db.execute(delete(model))
    db.add_all([Supplier(id=1, name="Acme Industrial"), Customer(id=1, name="Demo Retail Co")])
    db.flush()
    for i, (sku, name, cost, opening, current, buys, sells) in enumerate(PRODUCTS, start=1):
        db.add(Product(id=i, sku=sku, name=name, unit_cost=Decimal(cost), supplier_id=1))
        db.flush()
        db.add(Inventory(product_id=i, opening_quantity=opening, current_quantity=current))
        for q, c, d in buys:
            db.add(Purchase(product_id=i, supplier_id=1, quantity=q, unit_cost=Decimal(c), purchased_on=d))
        for q, p, d in sells:
            db.add(Sale(product_id=i, customer_id=1, quantity=q, unit_price=Decimal(p), sold_on=d))
    db.commit()


if __name__ == "__main__":
    from app.database.session import SessionLocal

    with SessionLocal() as session:
        seed(session)
    print("Seeded demonstration data")
