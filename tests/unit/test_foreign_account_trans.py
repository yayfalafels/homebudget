"""AccountTrans amounts for entries on foreign currency accounts.

The HomeBudget app stores the base currency value in amount and the account currency
value in currencyAmount for an expense or income on a foreign currency account, and
its AccountTrans row carries currencyAmount, so the account balance moves in the
account's own currency. These tests build a schema-only database from schema.json.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

import pytest

from homebudget.models import ExpenseDTO, IncomeDTO
from homebudget.repository import Repository

SCHEMA = Path(__file__).resolve().parents[1] / "schema.json"


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "foreign.db"
    statements = json.loads(SCHEMA.read_text(encoding="utf-8"))["statements"]
    with sqlite3.connect(path) as con:
        for s in statements:
            if s["type"] == "table":
                con.execute(s["sql"])
        con.execute("INSERT INTO Settings (currency) VALUES ('SGD')")
        con.execute("INSERT INTO DeviceInfo (key, deviceId, deviceName, isActive, isPrimary) VALUES (1, 'd', 'd', 'Y', 'Y')")
        con.execute("INSERT INTO Account (key, name, accountType, currency) VALUES (1, 'Bank SGD', 'Cash', 'SGD')")
        con.execute("INSERT INTO Account (key, name, accountType, currency) VALUES (2, 'Card USD', 'Cash', 'USD')")
        con.execute("INSERT INTO Category (key, name) VALUES (1, 'cole')")
        con.execute("INSERT INTO SubCategory (key, catKey, name) VALUES (1, 1, 'services')")
    return path


@contextmanager
def open_repo(path: Path):
    repo = Repository(path)
    repo.connect()
    try:
        yield repo
        repo.connection.commit()
    finally:
        repo.close()


def trans(path: Path, trans_type: int, key: int) -> float:
    with sqlite3.connect(path) as con:
        return con.execute(
            "SELECT transAmount FROM AccountTrans WHERE transType = ? AND transKey = ?", (trans_type, key)
        ).fetchone()[0]


def test_expense_on_foreign_account_carries_currency_amount(db_path: Path) -> None:
    with open_repo(db_path) as repo:
        rec = repo.insert_expense(ExpenseDTO(
            date=dt.date(2026, 2, 1), category="cole", subcategory="services", amount=Decimal("19.18"),
            account="Card USD", notes="fee", currency="USD", currency_amount=Decimal("15.00")))
    assert trans(db_path, 1, rec.key) == 15.0


def test_income_on_foreign_account_carries_currency_amount(db_path: Path) -> None:
    with open_repo(db_path) as repo:
        rec = repo.insert_income(IncomeDTO(
            date=dt.date(2026, 2, 1), name="Capital Gain and Loss", amount=Decimal("635.00"),
            account="Card USD", notes="gain", currency="USD", currency_amount=Decimal("500.00")))
    assert trans(db_path, 2, rec.key) == 500.0


def test_expense_on_base_account_carries_amount(db_path: Path) -> None:
    with open_repo(db_path) as repo:
        rec = repo.insert_expense(ExpenseDTO(
            date=dt.date(2026, 2, 1), category="cole", subcategory="services", amount=Decimal("16.66"),
            account="Bank SGD", notes="meal", currency="USD", currency_amount=Decimal("12.34")))
    assert trans(db_path, 1, rec.key) == 16.66


def test_update_on_foreign_account_follows_currency_amount(db_path: Path) -> None:
    with open_repo(db_path) as repo:
        rec = repo.insert_expense(ExpenseDTO(
            date=dt.date(2026, 2, 1), category="cole", subcategory="services", amount=Decimal("19.18"),
            account="Card USD", notes="fee", currency="USD", currency_amount=Decimal("15.00")))
        repo.update_expense(rec.key, currency="USD", currency_amount=Decimal("12.00"))
    assert trans(db_path, 1, rec.key) == 12.0
