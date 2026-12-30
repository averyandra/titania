# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

#### [0.3.1] - 2026-12-30
##### Fixed
* Enable `pool_pre_ping=True` and `pool_recycle=3600` in async SQLAlchemy engine to prevent stale database connection errors on first request after idle.

## [0.3.0] - 2026-12-29
### Added
- Dynamic `contacts` table and router for tracking people involved in receivables and debts.
- Unified `debts` table and router supporting both `Debt` (hutang) and `Receivable` (piutang / titip barang / talangan) with `category_id`, `item_name`, and `notes`.
- Settlement flow (`POST /debts/{id}/settle`) supporting different target wallets and automatic calculation/handling of overpayment or underpayment (`difference = paid_amount - amount`).
- `pending_receivables` and `pending_debts` summary fields in `GET /balance` and `GET /summary`.

### Changed
- Bumped `app_version` to `0.3.0` in `config.py`.

## [0.2.2] - 2026-12-28
### Fixed
- Fixed `AttributeError` in `POST /ai/audit` by aggregating saving balances from `SavingAllocation` instead of the removed `Saving.balance` column.
- Fixed `free_to_spend` calculation in the AI financial snapshot (`wallet_total - locked_total`).

## [0.2.1] - 2026-12-27
### Added
- Separation between total balance and available balance per wallet.
- Support for optional admin fees on inter-wallet transfers.
- Source wallet tracking for savings allocations.

### Changed
- Categorization split into `Income`, `Expense`, and `Refund` with sub-categories.

## [0.2.0] - 2026-12-27
### Added
- Integration with 3 Gemini AI models for auditing and daily insights.
- Savings system (`tabungan`) tracking.

## [0.1.0] - 2026-12-27
### Added
- Initial FastAPI MVP structure for wallets, balances, categories, and transactions.
```[cite: 1, 2, 3]