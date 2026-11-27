# Personal Finance | Finanzas Personales

[![Python tests](https://github.com/AbelRamirez-git/finanzas-personales/actions/workflows/tests.yml/badge.svg)](https://github.com/AbelRamirez-git/finanzas-personales/actions/workflows/tests.yml)

Local personal finance application built with Python, Flask and SQLite. A learning project and system under test for the [QA portfolio](https://github.com/AbelRamirez-git/qa-portafolio).

## Features

- Income and expenses recorded through text commands.
- Balance = total income − total expenses; manually tracked savings remain independent.
- Savings deposits, withdrawals and adjustments, with transaction history.
- Responsive Chart.js dashboard, category and monthly expense summaries.
- XLSX export, integer COP amounts and controlled input validation.

## Quick start (Windows PowerShell)

Requires Python 3.12 (CI target). Use a virtual environment and synthetic data for demonstrations.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m database.db
.\.venv\Scripts\python.exe web/app.py
```

Open http://127.0.0.1:5000. On Linux/macOS use `.venv/bin/python` instead.

## Example commands

```text
ingreso 1000000 salario
gasto 25000 comida
ahorrar 300000
establecer ahorro 500000
retirar ahorro 50000
saldo
resumen
ayuda
```

Enter integer amounts without punctuation. The sample data is fictional.

## Architecture

```text
Browser / Chart.js -> Flask (web/) -> Commands and queries (core/)
                                    -> SQLite (database/)
                                    -> Excel export (excel/)
Tests -> isolated temporary databases and workbooks
```

## Quality engineering

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- Domain tests: calculations, validation and savings rules.
- Regression tests: malformed amounts, concurrent savings and real XLSX contents.
- HTTP integration tests: empty dashboard, invalid JSON and persistence.
- [Test design and review findings](https://github.com/AbelRamirez-git/qa-portafolio).
- [CI execution history](https://github.com/AbelRamirez-git/finanzas-personales/actions).

## Security and limitations

This is a **local-only, single-user learning application**. The remote ngrok launcher is disabled and Flask debug mode is off. There is no authentication or production deployment configuration. Do not expose it to the internet. The database and generated Excel files are excluded from version control. Back up any existing database before migration or reset. Manual browser retesting and screenshots are pending; CI results are linked above. No real personal financial data should be committed.

## Author and development status

Abel Ramirez Munar — Systems Engineering student. This personal project includes AI-assisted refactoring and test design. The repository is maintained as a learning project; no production-readiness claim is made.
