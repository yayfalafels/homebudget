# Release 2.2.2 - Mixed Currency Transfer Update

In this release

1. **Mixed Currency Transfer Update**: updating a transfer between accounts of two currencies now writes each account's own amount. See [issue 010](https://github.com/yayfalafels/homebudget/issues/10).

## 01 Mixed currency transfer update

`update_transfer` wrote the to account's amount to both `AccountTrans` legs. For a transfer from an SGD account to a USD account, an update left the from account's leg in USD, so the from account balance moved by the wrong amount. The `Transfer` row and the `UpdateTransfer` sync payload were correct. Only the local `AccountTrans` rows were wrong, so other devices were not affected. An update that changed `currency_amount` alone also left the from leg stale.

The from leg is now written from `Transfer.currencyAmount` and the to leg from `Transfer.amount`, as `insert_transfer` does. The legs are rewritten when either value changes. Same-currency transfers, notes-only updates and the sync payload are unchanged.

The fault was in every release that has `update_transfer`, up to 2.2.1. A mixed-currency transfer that was updated with one of those releases has a wrong from leg and should be checked, or deleted and added again.

A mixed-currency update must pass the from account's currency, `currency_amount` and an explicit `exchange_rate` from the from currency to the to currency. The update path does not normalize or validate the currency as add does.

### Locations affected

- **src/python/homebudget/repository.py**: `update_transfer`, the write of the `AccountTrans` legs.

## 02 Tests

- **tests/integration/test_transfer_update_mixed_currency.py**: mixed-currency updates by `currency_amount` at two amounts, a same-currency amount update, a notes-only update and the sync payload, each through `update_transfer` and the batch update. The database is built in the test from `tests/schema.json`. The mixed-currency cases fail on 2.2.1.
