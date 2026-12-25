"""Regression tests for updating a mixed-currency transfer.

The fixture database is built in the test from tests/schema.json, so the tests
do not depend on a binary fixture. Accounts: DBS SGD and CASH SGD in the base
currency SGD, IBKR USD in USD.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from homebudget import TransferDTO
from homebudget.client import HomeBudgetClient
from homebudget.models import BatchOperation
from tests.utils.sync_payload import decode_sync_payload

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.json"
TRANSFER_OUT = 3
TRANSFER_IN = 4
RATE = "0.7906"


@pytest.fixture()
def mixed_db(tmp_path: Path) -> Path:
    """Database with a primary device, SGD base currency and SGD and USD accounts."""
    path = tmp_path / "mixed_currency.db"
    statements = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["statements"]
    tables = [s["sql"] for s in statements if s["type"] == "table"]
    with sqlite3.connect(path) as connection:
        for sql in tables:
            connection.execute(sql)
        connection.execute("INSERT INTO Settings (currency) VALUES ('SGD')")
        connection.execute(
            "INSERT INTO DeviceInfo (key, deviceId, deviceName, isActive, isPrimary) "
            "VALUES (1, 'device-1', 'test device', 'Y', 'Y')"
        )
        for key, name, currency in (
            (1, "DBS SGD", "SGD"),
            (2, "IBKR USD", "USD"),
            (3, "CASH SGD", "SGD"),
        ):
            connection.execute(
                "INSERT INTO Account (key, name, accountType, deviceIdKey, deviceKey, currency) "
                "VALUES (?, ?, 'Cash', 1, ?, ?)",
                (key, name, key, currency),
            )
        connection.commit()
    return path


def _seed_transfer(
    db_path: Path, to_key: int, amount: str, currency_amount: str, from_leg: str, to_leg: str
) -> int:
    """Insert a transfer as the wrapper stores it: currency and currencyAmount on the from side.

    A raw insert keeps the seed independent of the forex rate table, which the
    fixture does not carry.
    """
    with sqlite3.connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO Transfer (transferDate, fromAccount, toAccount, amount, notes, "
            "deviceIdKey, deviceKey, currency, currencyAmount) "
            "VALUES ('2026-09-08', 1, ?, ?, 'mixed currency update', 1, 1, 'SGD', ?)",
            (to_key, float(amount), currency_amount),
        )
        key = cursor.lastrowid
        for account_key, trans_type, leg in (
            (1, TRANSFER_OUT, from_leg),
            (to_key, TRANSFER_IN, to_leg),
        ):
            connection.execute(
                "INSERT INTO AccountTrans (accountKey, timeStamp, transType, transKey, "
                "transDate, transAmount, checked) "
                "VALUES (?, '2026-09-08 10:00:00', ?, ?, '2026-09-08', ?, 'N')",
                (account_key, trans_type, key, float(leg)),
            )
        connection.commit()
    return key


def _seed_mixed(db_path: Path) -> int:
    """DBS SGD 20000.00 to IBKR USD 15810.00."""
    return _seed_transfer(db_path, 2, "15810.00", "20000.00", "20000.00", "15810.00")


def _seed_same_currency(db_path: Path) -> int:
    """DBS SGD to CASH SGD, 100.00."""
    return _seed_transfer(db_path, 3, "100.00", "100.00", "100.00", "100.00")


def _state(db_path: Path, key: int) -> dict:
    with sqlite3.connect(db_path) as connection:
        transfer = connection.execute(
            "SELECT amount, currency, currencyAmount FROM Transfer WHERE key = ?", (key,)
        ).fetchone()
        legs = dict(
            connection.execute(
                "SELECT transType, transAmount FROM AccountTrans "
                "WHERE transKey = ? AND transType IN (?, ?)",
                (key, TRANSFER_OUT, TRANSFER_IN),
            ).fetchall()
        )
    return {
        "amount": transfer[0],
        "currency": transfer[1],
        "currency_amount": Decimal(transfer[2]),
        "from_leg": legs[TRANSFER_OUT],
        "to_leg": legs[TRANSFER_IN],
    }


def _update_direct(client, key, **kwargs):
    return client.update_transfer(key, **kwargs)


def _update_batch(client, key, **kwargs):
    parameters = {"key": key, **{k: str(v) for k, v in kwargs.items()}}
    result = client.batch([BatchOperation("transfer", "update", parameters)])
    assert not result.failed, result.failed
    return result.successful[0]


UPDATE_PATHS = pytest.mark.parametrize(
    "update", [_update_direct, _update_batch], ids=["client", "batch"]
)


@pytest.mark.sit
@UPDATE_PATHS
def test_mixed_update_writes_each_leg_in_its_own_currency(mixed_db, update) -> None:
    """T1: the reported failure. Both legs took the to account's amount."""
    key = _seed_mixed(mixed_db)
    with HomeBudgetClient(db_path=mixed_db) as client:
        update(
            client,
            key,
            currency="SGD",
            currency_amount=Decimal("20000.00"),
            exchange_rate=Decimal(RATE),
        )
    state = _state(mixed_db, key)
    assert state["amount"] == pytest.approx(15812.0)
    assert state["currency_amount"] == Decimal("20000.00")
    assert state["from_leg"] == pytest.approx(20000.0)
    assert state["to_leg"] == pytest.approx(15812.0)


@pytest.mark.sit
@UPDATE_PATHS
def test_mixed_update_new_amount(mixed_db, update) -> None:
    """T2: a different from amount moves the from leg and the to leg."""
    key = _seed_mixed(mixed_db)
    with HomeBudgetClient(db_path=mixed_db) as client:
        update(
            client,
            key,
            currency="SGD",
            currency_amount=Decimal("19000.00"),
            exchange_rate=Decimal(RATE),
        )
    state = _state(mixed_db, key)
    assert state["from_leg"] == pytest.approx(19000.0)
    assert state["to_leg"] == pytest.approx(15021.4)


@pytest.mark.sit
@UPDATE_PATHS
def test_same_currency_update_moves_both_legs(mixed_db, update) -> None:
    """T3: a same-currency amount update still writes the one amount to both legs."""
    key = _seed_same_currency(mixed_db)
    with HomeBudgetClient(db_path=mixed_db) as client:
        update(client, key, amount=Decimal("120.00"))
    state = _state(mixed_db, key)
    assert state["currency_amount"] == Decimal("120.00")
    assert state["from_leg"] == pytest.approx(120.0)
    assert state["to_leg"] == pytest.approx(120.0)


@pytest.mark.sit
@UPDATE_PATHS
def test_notes_update_leaves_legs_unchanged(mixed_db, update) -> None:
    """T4: a notes update does not touch the legs of a mixed transfer."""
    key = _seed_mixed(mixed_db)
    before = _state(mixed_db, key)
    with HomeBudgetClient(db_path=mixed_db) as client:
        update(client, key, notes="new notes")
    assert _state(mixed_db, key) == before


@pytest.mark.sit
def test_mixed_update_sync_payload(mixed_db) -> None:
    """T5: the UpdateTransfer sync payload carries the to amount and the from amount."""
    key = _seed_mixed(mixed_db)
    with HomeBudgetClient(db_path=mixed_db) as client:
        with sqlite3.connect(mixed_db) as connection:
            before = connection.execute("SELECT COUNT(*) FROM SyncUpdate").fetchone()[0]
        client.update_transfer(
            key,
            currency="SGD",
            currency_amount=Decimal("20000.00"),
            exchange_rate=Decimal(RATE),
        )
    with sqlite3.connect(mixed_db) as connection:
        rows = connection.execute(
            "SELECT payload FROM SyncUpdate ORDER BY key"
        ).fetchall()
    update_payloads = [decode_sync_payload(r[0]) for r in rows[before:]]
    assert update_payloads, "no sync entries for the update"
    for payload in update_payloads:
        assert payload["Operation"] == "UpdateTransfer"
        assert Decimal(payload["amount"]) == Decimal("15812.00")
        assert Decimal(payload["currencyAmount"]) == Decimal("20000.00")
        assert payload["currency"] == "SGD"
