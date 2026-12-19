# HomeBudget Python Wrapper

A Python library and CLI for managing HomeBudget transactions with full CRUD operations for expenses, income, and transfers.

see [HomeBudget Python Wrapper](https://yayfalafels.github.io/homebudget/) for complete documentation and usage guides.

## Release 2.2.0

for full release notes, see [220-payee-and-foreign-accounts.md](docs/releases/220/220-payee-and-foreign-accounts.md)

In this release

1. **Payee on Expenses**: expenses take an optional `payee`, read back on every record and carried in the mobile sync.
2. **Foreign Account Balances**: an expense or income on a foreign currency account now moves the account balance in the account's own currency.
3. **Sync Config Packaging**: `sync-config.json` now ships with the installed package.

## Features

- **Full CRUD Operations**: Create, read, update, delete for expenses, income, and transfers
- **Mixed Currency Support**: Handle transactions across accounts with different currencies
- **Automatic Sync**: Changes propagate to HomeBudget mobile apps
- **Batch Operations**: Import multiple transactions from CSV/JSON
- **Forex Rates**: Automatic foreign exchange rate fetching and caching
- **UI Control**: Automatic HomeBudget app management during database operations

## Installation

```bash
# Create and activate virtual environment
python -m venv env
source env/Scripts/activate

# install dependencies
pip install -r requirements.txt

# Install package
pip install -e homebudget-*.whl
```

## Configuration

Create `%USERPROFILE%\OneDrive\Documents\HomeBudgetData\hb-config.json`:

```json
{
  "db_path": "C:\\Users\\<USERNAME>\\OneDrive\\Documents\\HomeBudgetData\\Data\\homebudget.db",
  "sync_enabled": true,
  "base_currency": "SGD"
}
```

## Usage: Add an expense

**CLI:**
```bash
homebudget expense add --date 2026-02-20 --category "Food (Basic)" --subcategory "Cheap restaurant" --amount 25.50 --account "Wallet" --notes "Lunch with friends"
```

**Public interface:**
```python
from homebudget import HomeBudgetClient, ExpenseDTO
from decimal import Decimal
import datetime

with HomeBudgetClient() as client:
    expense = ExpenseDTO(
        date=datetime.date(2026, 2, 20),
        category="Food",
        subcategory="Restaurant",
        amount=Decimal("25.50"),
        account="Wallet"
    )
    saved = client.add_expense(expense)
    print(f"Added expense {saved.key}")
```
