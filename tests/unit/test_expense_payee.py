"""Payee on expenses: storage, read back, update and the sync payload.

An expense names its payee by name. The repository stores Payee.key in Expense.payeeKey,
and the AddExpense and UpdateExpense payloads carry the payee's device key and device id,
resolved the same way as the account and category, or 0 and "" with no payee. These
tests build a schema-only database from schema.json.
"""
from __future__ import annotations

import base64
import datetime as dt
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import zlib

import pytest

from homebudget.client import HomeBudgetClient
from homebudget.exceptions import NotFoundError
from homebudget.models import BatchOperation, ExpenseDTO

SCHEMA = Path(__file__).resolve().parents[1] / "schema.json"
DEVICE = "448cc747-79b2-46bf-93e2-4f62a91d4fe6"


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "payee.db"
    statements = json.loads(SCHEMA.read_text(encoding="utf-8"))["statements"]
    with sqlite3.connect(path) as con:
        for s in statements:
            if s["type"] == "table":
                con.execute(s["sql"])
        con.execute("INSERT INTO Settings (currency) VALUES ('SGD')")
        con.execute("INSERT INTO DeviceInfo (key, deviceId, deviceName, isActive, isPrimary) "
                    f"VALUES (1, '{DEVICE}', 'desk', 'Y', 'Y')")
        con.execute("INSERT INTO Account (key, name, accountType, currency, deviceIdKey, deviceKey) "
                    "VALUES (1, 'Bank SGD', 'Cash', 'SGD', 1, 3)")
        con.execute("INSERT INTO Category (key, name, deviceIdKey, deviceKey) VALUES (1, 'cole', 1, 12)")
        con.execute("INSERT INTO SubCategory (key, catKey, name, deviceIdKey, deviceKey) VALUES (1, 1, 'food', 1, 49)")
        con.execute("INSERT INTO Payee (key, name, deviceIdKey, deviceKey) VALUES (7, 'Black Sheep', 1, 76)")
        con.execute("INSERT INTO Payee (key, name, deviceIdKey, deviceKey) VALUES (8, 'NTUC', 1, 23)")
    return path


def client(path: Path) -> HomeBudgetClient:
    return HomeBudgetClient(db_path=path, enable_sync=True, enable_ui_control=False, enable_forex_rates=False)


def payloads(path: Path) -> list[dict]:
    out = []
    with sqlite3.connect(path) as con:
        for (raw,) in con.execute("SELECT payload FROM SyncUpdate ORDER BY key"):
            s = raw.replace("-", "+").replace("_", "/")
            s += "=" * (-len(s) % 4)
            out.append(json.loads(zlib.decompressobj().decompress(base64.b64decode(s))))
    return out


def payee_key(path: Path, key: int) -> int:
    with sqlite3.connect(path) as con:
        return con.execute("SELECT payeeKey FROM Expense WHERE key = ?", (key,)).fetchone()[0]


def add(c: HomeBudgetClient, payee: str | None, notes: str = "pints"):
    return c.add_expense(ExpenseDTO(date=dt.date(2026, 4, 22), category="cole", subcategory="food",
                                    amount=Decimal("39.35"), account="Bank SGD", notes=notes, payee=payee))


def test_add_with_payee_stores_key_and_syncs_device_fields(db_path: Path) -> None:
    c = client(db_path)
    with c:
        rec = add(c, "Black Sheep")
    assert payee_key(db_path, rec.key) == 7
    p = payloads(db_path)[-1]
    assert p["Operation"] == "AddExpense"
    assert p["payeeDeviceKey"] == 76
    assert p["payeeDeviceId"] == DEVICE


def test_add_without_payee_keeps_zero(db_path: Path) -> None:
    c = client(db_path)
    with c:
        rec = add(c, None)
    assert payee_key(db_path, rec.key) == 0
    p = payloads(db_path)[-1]
    assert p["payeeDeviceKey"] == 0
    assert p["payeeDeviceId"] == ""


def test_read_back_returns_payee_name(db_path: Path) -> None:
    c = client(db_path)
    with c:
        rec = add(c, "Black Sheep")
        assert c.get_expense(rec.key).payee == "Black Sheep"


def test_batch_update_sets_payee_and_sync_carries_it(db_path: Path) -> None:
    c = client(db_path)
    with c:
        rec = add(c, None)
        result = c.batch([BatchOperation("expense", "update", {"key": rec.key, "payee": "NTUC"})],
                         continue_on_error=False)
    assert not result.failed
    assert payee_key(db_path, rec.key) == 8
    p = payloads(db_path)[-1]
    assert p["Operation"] == "UpdateExpense"
    assert p["payeeDeviceKey"] == 23


def test_update_of_other_field_keeps_payee_in_sync(db_path: Path) -> None:
    c = client(db_path)
    with c:
        rec = add(c, "Black Sheep")
        c.update_expense(rec.key, notes="pints and fries")
    assert payee_key(db_path, rec.key) == 7
    assert payloads(db_path)[-1]["payeeDeviceKey"] == 76


def test_unknown_payee_is_refused(db_path: Path) -> None:
    c = client(db_path)
    with c, pytest.raises(NotFoundError):
        add(c, "Nobody")
