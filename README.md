# SAP Fiori Finance Automation

Python desktop tool that automates the daily collection and upload of bank remittance files to SAP Fiori and processes the resulting accounting entries automatically.

---

## The Problem

The finance team handled this workflow manually every day, once or twice:

1. Open each company's network folder individually, check for new bank statement and payment return files
2. Upload each file to SAP Fiori's incoming payments module one by one
3. After SAP processed them, navigate to the GL entry view, identify which documents needed manual counterpart entries (reversals, bank fees, automatic income, inter-company transfers), and post each one by hand

With multiple companies to cover, this was slow, repetitive, and prone to human error — wrong accounts, duplicate entries, or skipped documents.

---

## How It Works

The tool has three stages, each selectable independently via a GUI:

**Stage 1 — File Discovery**
Scans each company's `EXTRATO` and `PAGAMENTO/RETORNO` network folders for files modified after a reference timestamp (stored in `status.txt`). Only new files since the last run are collected, avoiding duplicates. All found files are staged in a local `Remessas para importar/` folder.

**Stage 2 — SAP Upload**
Uses [Playwright](https://playwright.dev/python/) to open SAP Fiori in a Chromium browser (visible or headless), authenticate via saved session or credentials entered in the GUI, and upload all staged files through the incoming payments upload dialog. After upload the timestamp is updated so the next run starts from now.

**Stage 3 — Accounting Entries**
Navigates to the GL line item view, exports the list of pending documents to Excel, and classifies each one using the rules in `Lançamentos.txt` (pattern → action mapping). It then posts the appropriate entries automatically:

- **Reversals** — reverses the original document via the standard reversal transaction
- **Bank expenses** — posts a GL debit entry to the configured bank expense account
- **Automatic income** — posts a GL credit entry to the configured income account
- **Inter-company transfers** — matches positive/negative pairs by value and company, then posts the transfer entry

The GUI shows live progress per stage, a colour-coded log, and an elapsed timer.

---

## Tech Stack

- Python 3.8+
- [Playwright](https://playwright.dev/python/) — browser automation for SAP Fiori
- [pandas](https://pandas.pydata.org/) + [openpyxl](https://openpyxl.readthedocs.io/) — Excel export processing
- [tkinter](https://docs.python.org/3/library/tkinter.html) — desktop GUI
- Windows (uses `ctypes` to prevent sleep during long runs)

---

## Features

- Incremental file discovery — only processes files newer than the last run
- Persistent browser session — saves auth state to `auth_state.json` to avoid re-login
- Pattern-based entry classification via `Lançamentos.txt` (supports wildcards `***`)
- Idempotent GL posting — logs posted entries per day to avoid duplicates on retry
- Headless mode — run without a visible browser window
- Stage selection — run any combination of the three stages independently
- Live GUI with phase indicators, colour-coded log, and elapsed timer
- Sleep prevention — keeps Windows awake for the full run

---

## Setup

### Requirements

```bash
pip install -r requirements.txt
playwright install chromium
```

> Tkinter is included with standard Python on Windows. If missing: `pip install tk`

### Configuration

Copy the template and fill in your values:

```bash
cp config.json.template config.json
```

Edit `config.json`:

```json
{
  "headless": false,
  "sap_url": "https://your-fiori-host/sap/bc/ui2/flp/FioriLaunchpad.html",
  "base_path": "\\\\fileserver\\share",
  "empresas": ["COMPANY_A", "COMPANY_B"],
  "gl_accounts": {
    "bank_expense_debit": "your_gl_account",
    "auto_income_credit": "your_gl_account"
  },
  "special_company_code": "",
  "pep_codes": {
    "despesas": "your_wbs_element",
    "rendimento": "your_wbs_element"
  }
}
```

`special_company_code` and `pep_codes` are optional — leave blank if your SAP setup does not use WBS elements for these entries.

### Entry Rules (`Lançamentos.txt`)

Each line maps a transaction description pattern to an action:

```
PATTERN : ACTION
```

Supported actions: `ESTORNAR`, `TRANSFERÊNCIA`, `DESPESAS BANCARIAS`, `RENDIMENTO AUTOMÁTICO`

Use `***` as a wildcard suffix: `TED ENVIADO*** : TRANSFERÊNCIA`

### Running

```bash
python Separador_de_remessa_correto.py
```

Or double-click `Executar.bat` on Windows.

---

## Project Structure

```
.
├── Separador_de_remessa_correto.py   # Main application
├── Lançamentos.txt                   # Entry classification rules
├── Executar.bat                      # Windows launcher
├── config.json.template              # Configuration template (copy → config.json)
├── requirements.txt
└── .gitignore
```

**Runtime files (git-ignored):**

```
config.json                   # Your private configuration
auth_state.json               # Saved SAP browser session
status.txt                    # Timestamp of last successful run
Remessas para importar/       # Staged files awaiting upload
Logs/                         # Per-day posting logs
```
