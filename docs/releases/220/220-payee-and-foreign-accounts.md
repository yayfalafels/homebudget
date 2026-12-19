# Release 2.2.0 - Payee on Expenses and Foreign Account Handling

In this release

1. **Payee on Expenses**: expenses take an optional `payee`, the payee is read back on every expense record, and the mobile sync carries it.
2. **Foreign Account Balances**: an expense or income on a foreign currency account now moves the account balance in the account's own currency.
3. **Sync Config Packaging**: `sync-config.json` now ships with the installed package.

## 01 Payee on expenses

Expenses always saved payee key 0, and every expense record read back with no payee. An update through the wrapper then sent payee 0 to the mobile device, which could clear a payee set there.

An expense add, update or batch operation now takes `payee`, the name of an existing Payee. An unknown name raises `NotFoundError`, and the wrapper never creates a payee. The AddExpense and UpdateExpense sync payloads carry the payee's `payeeDeviceKey` and `payeeDeviceId`, resolved the same way as the account and the category, or 0 and an empty string with no payee. An update to another field keeps the payee on the mobile device. A `payee` of an empty string on an update clears it.

```json
{
  "resource": "expense",
  "operation": "update",
  "parameters": {"key": 1293, "payee": "Black Sheep"}
}
```

### Locations affected

- **src/python/homebudget/repository.py**: `insert_expense` stores the payee key, `update_expense` takes `payee`, `get_expense` and `list_expenses` return the payee name, and `_get_payee_key` resolves a name.
- **src/python/homebudget/client.py**: `update_expense`, the batch add and update paths, and currency inference carry `payee`.
- **src/python/homebudget/sync.py** and **sync-config.json**: the payee fields of AddExpense and UpdateExpense are `entity_device_key` and `entity_device_id` fields marked `optional`.
- **docs/methods.md**, **docs/cli-guide.md** and **docs/sync-update.md**: payee parameter and payload.

## 02 Foreign account balances

On an account whose currency differs from the base currency, the HomeBudget app stores the base currency value in `amount`, the account currency value in `currencyAmount`, and `currencyAmount` in the AccountTrans row, so the account balance moves in its own currency. The wrapper wrote `amount`, the base value, to AccountTrans for an expense or income, so a USD account balance moved by the SGD value.

The wrapper now writes `currencyAmount` to AccountTrans for an expense or income on an account whose currency differs from the base currency, on add and on update. Transfers were already correct, and a base currency account is unchanged.

### Upgrade check

Entries written by an earlier version on a foreign currency account carry the base value in AccountTrans. This read-only query lists them, and each needs its AccountTrans amount set to its `currencyAmount`, which an `update` through the wrapper does. Run it for expenses, and again with `Income`, `addIncomeTo` and `transType = 2` for incomes.

```sql
SELECT a.name, x.key, x.date, x.amount, x.currencyAmount, t.transAmount
FROM Expense x
JOIN Account a ON a.key = x.payFrom
JOIN AccountTrans t ON t.transType = 1 AND t.transKey = x.key
WHERE a.currency != (SELECT currency FROM Settings LIMIT 1)
  AND ABS(t.transAmount - CAST(x.currencyAmount AS REAL)) > 0.005;
```

### Locations affected

- **src/python/homebudget/repository.py**: `_account_trans_amount` and `_sync_account_trans` choose the AccountTrans amount, used by `insert_expense`, `insert_income`, `update_expense` and `update_income`.
- **docs/methods.md**: how foreign currency amounts are stored.

## 03 Sync config packaging

`sync-config.json` drives the SyncUpdate payloads, but the built package left it out. An install from a wheel or a reinstall kept a stale copy, so a change to the sync fields never reached the installed wrapper. The file is now declared as package data.

### Locations affected

- **pyproject.toml**: `[tool.setuptools.package-data]` includes `*.json` for the `homebudget` package.

## 04 Tests

- **tests/unit/test_expense_payee.py**: payee storage, read back, update, batch and the decoded sync payload. Five of the six cases fail on 2.1.1.
- **tests/unit/test_foreign_account_trans.py**: AccountTrans amounts on foreign and base currency accounts, on add and update. Three of the four cases fail on 2.1.1.
