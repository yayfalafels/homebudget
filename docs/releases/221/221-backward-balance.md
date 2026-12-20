# Release 2.2.1 - Backward Account Balance

In this release

1. **Backward Account Balance**: `get_account_balance` and `hb account balance` now return the right figure for a date before the latest balance record. See [issue 009](https://github.com/yayfalafels/homebudget/issues/9).

## 01 Backward account balance

For a query date before the latest balance record, the balance was wrong on any account with expenses in that range. Stored amounts are positive and the transaction type gives the direction, but income and expense were summed together and subtracted, so expenses were applied backwards. Entries dated on the query date were also left out.

Income and transfer in are now subtracted from the record amount, and expense and transfer out are added back, for entries dated `query_date <= date < reconcile_date`. The balance for a date before the record is the balance before that day's entries.

The fault was in every release from 2.1.0 to 2.2.0. A figure for a past date taken with one of those releases should be read again.

The forward calculation, for dates after the record, is unchanged.

### Locations affected

- **src/python/homebudget/repository.py**: the backward branch of `get_account_balance`.

## 02 Tests

- **tests/integration/test_balance.py**: all four entry types, and the query date and record date boundaries. Both new cases fail on 2.2.0.
