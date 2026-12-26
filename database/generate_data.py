"""Deterministic, configurable sample-data generation for the ecommerce schema."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterator


CITIES = [("Chennai", "Tamil Nadu"), ("Bengaluru", "Karnataka"), ("Hyderabad", "Telangana"), ("Mumbai", "Maharashtra"), ("Delhi", "Delhi")]
CATEGORIES = ["Electronics", "Home", "Books", "Fashion", "Sports", "Beauty"]
STATUSES = ["pending", "processing", "shipped", "delivered", "cancelled"]
PAYMENTS = ["pending", "paid", "failed", "refunded"]


def _date_between(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randrange((end - start).days + 1))


def customer_rows(count: int, seed: int = 42) -> Iterator[tuple]:
    rng = random.Random(seed)
    for number in range(1, count + 1):
        city, state = rng.choice(CITIES)
        yield (f"Customer {number:06d}", f"customer{number:06d}@example.com", f"+91-90000{number % 100000:05d}", city, state, "India", _date_between(rng, date(2018, 1, 1), date(2025, 12, 31)))


def product_rows(count: int, seed: int = 43) -> Iterator[tuple]:
    rng = random.Random(seed)
    for number in range(1, count + 1):
        yield (f"{rng.choice(CATEGORIES)} Product {number:05d}", rng.choice(CATEGORIES), Decimal(str(round(rng.uniform(49.0, 250000.0), 2))), rng.randint(0, 5000), datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 2500)))


def order_rows(count: int, customer_count: int, seed: int = 44) -> Iterator[tuple]:
    rng = random.Random(seed)
    for number in range(1, count + 1):
        yield (rng.randint(1, customer_count), datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 1825)), Decimal("0.00"), rng.choices(STATUSES, weights=[5, 10, 15, 65, 5])[0], rng.choices(PAYMENTS, weights=[5, 85, 3, 7])[0])


def order_item_rows(count: int, order_count: int, product_count: int, seed: int = 45) -> Iterator[tuple]:
    rng = random.Random(seed)
    for _ in range(count):
        quantity = rng.randint(1, 5)
        unit_price = Decimal(str(round(rng.uniform(49.0, 250000.0), 2)))
        yield (rng.randint(1, order_count), rng.randint(1, product_count), quantity, unit_price, unit_price * quantity)
