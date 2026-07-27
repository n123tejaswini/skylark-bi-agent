# 🚁 Skylark BI Agent

> An AI-powered business intelligence chatbot for **Skylark Drones** — talk to your monday.com pipeline and operations data in plain English.

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.39-FF4B4B.svg)](https://streamlit.io)
[![LangChain](https://img.shields.io/badge/LangChain-0.3.7-1C3C3C.svg)](https://python.langchain.com)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](#license)

Skylark BI Agent is a founder-grade analytics copilot. It connects directly to two live
[monday.com](https://monday.com) boards — **Deals Pipeline** and **Work Orders** — normalises them
into clean pandas DataFrames, and lets the leadership team ask high-level, cross-board business
questions in a chat interface. The agent executes pandas code on the live data, returns concrete
numbers (not vague summaries), and surfaces data-quality caveats alongside every answer.

Designed for Skylark Drones, an Indian drone-services company, with Indian number formatting
(₹ and crores), an energy-sector taxonomy, and a deal-stage lifecycle (A–O) baked in.

---

## ✨ Features

- **🧠 Natural-language BI** — Ask "what's stuck in the energy pipeline?" instead of writing SQL.
- **📊 Cross-board analytics** — Joins the *Deals Pipeline* board with the *Work Orders* board
  in-memory so the agent can reason across sales, delivery, and receivables.
- **🔌 Live data from monday.com** — GraphQL client with rate-limit retries, pagination, and
  board metadata caching. No CSVs to upload; refresh and you have the latest state.
- **🧮 Tool-calling pandas agent** — Built on LangChain's `create_pandas_dataframe_agent`; the
  LLM writes Python, executes it in a sandboxed REPL, and returns the computed answer.
- **⚡ Two LLM backends** — **Groq** (default, llama-3.3-70b-versatile) for speed, **Google
  Gemini** as automatic fallback. Switchable from the sidebar.
- **⚡ Quick Actions** — One-click prompts for the three most common founder questions:
  Energy Sector Pipeline, Operational Bottlenecks, Leadership Update.
- **⚠️ Data-quality caveats** — Normalisation surfaces every dropped row, missing probability,
  stale receivable, etc., and injects them into the agent prompt so answers are honest.
- **🇮🇳 India-aware** — INR formatting, crores for large totals, sector taxonomy (Renewables,
  Powerline, Mining, Railways, …), fiscal-quarter derivation.
- **🔄 Conversation memory** — Last 6 turns injected into the prompt for follow-up questions.
- **🎨 Branded UI** — Custom Inter font, teal→blue gradient header, hidden Streamlit branding.
- **🚀 One-click deploy** — Streamlit Community Cloud, ngrok, or any container host.

---

## 🏗️ Architecture

```
┌──────────────┐    GraphQL     ┌─────────────────────┐
│  monday.com  │ ─────────────► │  MondayClient       │
│  Deals + WO  │                │  + retry/429 backoff│
└──────────────┘                └──────────┬──────────┘
                                           │ BoardItem list
                                           ▼
                              ┌────────────────────────┐
                              │  Normalizer            │
                              │  (rename, coerce,      │
                              │   derived columns,     │
                              │   caveats)             │
                              └──────────┬─────────────┘
                                         │ df_deals, df_work_orders
                                         ▼
┌──────────────┐  prompt+history  ┌──────────────────────┐
│   Streamlit  │ ───────────────► │  LangChain pandas    │
│   chat UI    │ ◄─────────────── │  dataframe agent     │
└──────────────┘   answer+steps   │  (Groq / Gemini)     │
                                  └──────────────────────┘
```

The agent executes arbitrary pandas code in a `PythonAstREPLTool` against the two DataFrames.
That is the core trade-off — maximum analytic flexibility in exchange for a trusted,
founder-only deployment surface.

---

## 🧰 Tech Stack

| Layer            | Library                                   |
|------------------|-------------------------------------------|
| UI               | Streamlit 1.39                            |
| Agent framework  | LangChain 0.3.7 + langchain-experimental  |
| LLM providers    | langchain-groq, langchain-google-genai    |
| Data             | pandas 2.2                                |
| Validation       | pydantic 2.9, pydantic-settings 2.6      |
| HTTP             | requests 2.32                             |
| Resilience       | tenacity 9.0 (rate-limit retry)          |
| Config           | python-dotenv, Streamlit secrets         |
| Logging          | stdlib logging + JSON formatter          |
| Runtime          | Python 3.12                               |

---

## 📋 Prerequisites

- **Python 3.12** (see `runtime.txt`)
- A **monday.com** workspace with at least two boards (one for Deals, one for Work Orders)
- A **Groq** API key — sign up free at [console.groq.com](https://console.groq.com)
- _Optional_: a **Google Gemini** API key for fallback
- _Optional_: [ngrok](https://ngrok.com/download) if you want a public URL for demos

---

## 🚀 Installation

### 1. Clone the repo

```bash
git clone https://github.com/n123tejaswini/skylark-bi-agent.git
cd skylark-bi-agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure secrets

Copy the example file and fill in your real values:

```bash
cp .env.example .env        # macOS / Linux
copy .env.example .env      # Windows
```

`.env` is gitignored. **Never commit it.**

```ini
GROQ_API_KEY=gsk_...
GEMINI_API_KEY=AIza...              # optional, used as fallback
MONDAY_API_KEY=eyJ...
MONDAY_DEALS_BOARD_ID=5030220426    # numeric ID from your board URL
MONDAY_WO_BOARD_ID=5030220425
LLM_PROVIDER=groq
LLM_MODEL=llama-3.3-70b-versatile
```

> The board ID is the **numeric** part of the monday.com board URL
> (`https://<workspace>.monday.com/boards/5030220426` → `5030220426`).

---

## ▶️ Running Locally

### One command

**Windows (PowerShell):**
```powershell
.\run.ps1
```

**Windows (CMD):**
```bat
run.bat
```

**macOS / Linux:**
```bash
PYTHONPATH=. ./.venv/bin/streamlit run app.py --server.port 8501
```

The app opens at <http://localhost:8501>. Keep the terminal open — Ctrl+C stops it.

### First-time flow

1. Open the sidebar.
2. Paste your **Monday API key**, **Groq API key**, and the two **board IDs**.
3. Pick a model from the dropdown.
4. Click **🔌 Connect**. You'll see a green "Connected to *Board Name*" banner.
5. The **Live Snapshot** panel populates with active deals, pipeline in ₹ Cr, work-order count, and stuck WOs.
6. Ask away — or use a ⚡ Quick Action button.

---

## 🧠 What can you ask?

The agent is a senior BI analyst with a strict output contract (Answer → Reasoning → Data quality notes).
It is grounded in the two DataFrames only — no hallucinated columns.

### ⚡ Quick Actions (one click)

| Button | What it does |
|---|---|
| **⚡ Energy Sector Pipeline** | Active deals, weighted value in ₹ Cr, top 3 deal stages for Renewables + Powerline. |
| **🚧 Operational Bottlenecks** | Stuck WOs (Not Started / Pause / Details pending > 30 days), overdue receivables (> 90 days), partially billed work. |
| **📊 Leadership Update** | 4-section briefing: Executive Summary, Pipeline Health, Operational Risks, Recommended Actions. |

### Free-form examples

- *"Top 5 sectors by weighted pipeline value this quarter."*
- *"How many work orders are stuck in Renewables, and what is the total amount at risk?"*
- *"What is our average collection efficiency for Powerline deals won in Q1?"*
- *"List deals where the masked value is missing but the deal stage is Negotiations."*
- *"Show me receivables over 90 days old grouped by sector."*

### Watch out

- "Energy" maps to **Renewables + Powerline** by default. If you mean just solar or just wind, say so.
- Time bounds are relative — "this quarter" uses the server's current date.
- All monetary values are INR; large totals are auto-formatted as crores (₹1.23 Cr).

---

## 📊 Data Model

### `df_deals` (12 base + 5 derived)

| Column | Type | Notes |
|---|---|---|
| `deal_name`, `owner_code`, `client_code` | str | identifiers |
| `deal_status` | str | `Won` / `Dead` / `Open` / `On Hold` |
| `close_date_a`, `tentative_close_date`, `created_date` | date | created_date falls back to item timestamp |
| `closure_probability` | float | mapped from `High`/`Medium`/`Low` → 1.0/0.5/0.2 |
| `masked_deal_value` | float | noisy sales estimate; ~50% missing |
| `deal_stage` | str | A–O + Project Completed (see below) |
| `product_deal`, `sector_service` | str | sector filtered to known taxonomy |
| `weighted_value` | float | masked_deal_value × closure_probability |
| `is_won`, `is_dead`, `is_open` | bool | derived from status + stage |
| `fiscal_quarter` | period | derived from created_date |

### `df_work_orders` (32 base + 4 derived)

Key columns: `deal_name`, `customer_code`, `serial_no`, `execution_status`, `date_of_po_loi`,
`sector`, `amount_excl_gst`, `amount_incl_gst`, `billed_value_*`, `collected_amount`,
`amount_to_be_billed_*`, `amount_receivable`, `qty_by_ops` / `qty_as_per_po` / `qty_billed` /
`balance_qty`, `invoice_status`, `expected_billing_month`, `actual_collection_month`,
`collection_status`, `billing_status`, `ar_priority_account`.

Derived: `days_since_po`, `is_stuck` (Not Started / Pause / Details pending > 30 days),
`is_overdue_receivable` (receivable > 0 + last_invoice_date > 90 days old),
`collection_efficiency` (collected / billed).

### Deal stage lifecycle (A–O + Project Completed)

```
A. Lead Generated     B. Sales Qualified     C. Demo Done
D. Feasibility        E. Proposal Sent       F. Negotiations
G. Project Won        H. Work Order Received I. POC
J. Invoice sent       K. Amount Accrued      L. Project Lost
M. Projects On Hold   N. Not relevant        O. Not Relevant at all
                      Project Completed
```

**Composite rules** — `is_won` = `deal_status == "Won"` OR stage in G/H/I/J/K/Project Completed.
`is_dead` = `deal_status == "Dead"` OR stage in L/N/O. `is_open` = everything else.

### Sector taxonomy (known values)

`Renewables`, `Mining`, `Powerline`, `Railways`, `Construction`, `DSP`, `Tender`, `Others`,
`Manufacturing`, `Security and Surveillance`, `Aviation`. Aliases (`renewable`, `power line`,
`railway`, `mine`) are normalised.

---

## 🧪 Testing

```bash
# Run the full test suite
python -m pytest tests/

# Smoke-test the normalizer against the bundled sample CSVs
python scripts/smoke_normalizer.py

# Inspect a fresh DataFrame
python scripts/inspect_data.py
```

The normalizer smoke test ships with sample `data/deals.csv` and `data/work_orders.csv`
(cached snapshots) so the pipeline can be validated without hitting monday.com.

---

## ☁️ Deployment

Three options, ordered from easiest to most flexible. Full details in [DEPLOY.md](DEPLOY.md).

### Option A — Streamlit Community Cloud (recommended, free permanent URL)

1. Push the repo to GitHub (without `.env` or `.streamlit/secrets.toml`).
2. Sign in at [share.streamlit.io](https://share.streamlit.io), click **New app**.
3. Point it at `app.py` on `main`.
4. Open **Advanced settings → Secrets** and paste the contents of
   `.streamlit/secrets.toml.example`, filled in with your real keys.
5. Click **Deploy**. First build takes 2–5 minutes. The URL becomes
   `https://skylark-bi-agent-<your-name>.streamlit.app` and auto-connects on load.

### Option B — ngrok (instant temporary URL for demos)

```bash
streamlit run app.py        # in one terminal
ngrok http 8501             # in another
```

Share the `https://….ngrok-free.app` URL. Tunnel dies when you stop ngrok.

### Option C — Railway / Render / Fly.io

All run Streamlit out of the box. Use this start command:

```bash
streamlit run app.py --server.port $PORT --server.address 0.0.0.0
```

---

## 📁 Project Structure

```
skylark-bi-agent/
├── app.py                          # Streamlit entry point
├── requirements.txt                # Pinned deps
├── runtime.txt                     # python-3.12
├── run.ps1 / run.bat               # Windows launchers
├── .env.example                    # Template for local secrets
├── .streamlit/
│   ├── config.toml                 # Theme + upload limits
│   └── secrets.toml.example        # Template for Streamlit Cloud
├── data/                           # Sample CSVs (cached snapshots)
│   ├── deals.csv
│   └── work_orders.csv
├── src/
│   ├── config.py                   # Pydantic Settings (env / st.secrets)
│   ├── llm_factory.py              # Groq / Gemini chat model factory
│   ├── agent/
│   │   ├── bi_agent.py             # Orchestrates fetch + normalise + LLM
│   │   ├── prompts.py              # SYSTEM_PROMPT, quick actions
│   │   └── caveats.py              # Data-quality caveat tracker
│   ├── monday/
│   │   ├── client.py               # GraphQL client + pagination + 429 retry
│   │   ├── normalizer.py           # → clean pandas DataFrames
│   │   └── schema.py               # Pydantic models for API responses
│   ├── ui/
│   │   ├── chat.py                 # Chat message rendering
│   │   ├── sidebar.py              # API key / board ID form
│   │   ├── quick_actions.py        # One-click prompt buttons
│   │   └── theme.py                # Inter font + Skylark gradient
│   └── utils/
│       ├── format.py               # Indian number helpers
│       ├── logger.py               # JSON-formatted logging
│       └── retry.py                # Tenacity-based 429 backoff
├── scripts/
│   ├── inspect_data.py             # Quick DataFrame peek
│   └── smoke_normalizer.py         # End-to-end normalizer smoke test
├── tests/                          # pytest suite
└── docs/
    ├── decision_log.md             # Architecture & design rationale
    └── loom_script.md              # Demo video script
```

---

## 🔐 Security Notes

- **The agent executes Python.** This is a deliberate trade-off — pandas in a REPL gives you
  arbitrary analytics. The app is scoped to a **trusted, founder-only** deployment; do not
  expose it to untrusted users.
- **Never commit `.env` or `.streamlit/secrets.toml`.** Both are gitignored.
- API keys are password-masked in the sidebar (`type="password"`). The settings are stored in
  `st.session_state` and redacted in logs (only their presence is reported, never the value).
- The Monday client is read-only — it calls `boards` and `items_page` queries, never mutations.

---

## 🛠️ Troubleshooting

| Symptom | Fix |
|---|---|
| `Board 1234567890 was not found` | The board ID is still the placeholder. Open the board in monday and copy the numeric ID from the URL. |
| `Invalid Monday API key (401)` | Regenerate the token at monday.com → Profile → Developers. |
| `Unsupported groq model 'X'` | The chosen model isn't in the allowlist. Pick one from the dropdown — only tool-calling models are listed. |
| Agent returns "I had trouble analyzing that" | Rephrase or be more specific. Open the 🧠 **Show my reasoning** expander to see the failing Python step. |
| `Failed to load deals board: …` | The exception is surfaced as a runtime caveat in the answer and the DataFrame is empty for that board. |
| `Data quality: 23 work orders have amount_receivable > 0 but no collection date` | Expected on partial datasets — the caveat is a warning, not a failure. |

---

## 🗺️ Roadmap

- [ ] **MongoDB / Postgres adapter** for caching normalised boards (currently a full re-fetch per session)
- [ ] **Multi-tenant** board configurations
- [ ] **Scheduled snapshots** and trend deltas vs. last week
- [ ] **CSV / XLSX export** of agent-generated tables
- [ ] **Auth gate** for hosted deployments
- [ ] **Eval harness** with a golden question set

---

## 📚 Further Reading

- [DEPLOY.md](DEPLOY.md) — Step-by-step deployment guide for Streamlit Cloud, ngrok, and others.
- [docs/decision_log.md](docs/decision_log.md) — Why this stack, why pandas-REPL, what we considered.
- [docs/loom_script.md](docs/loom_script.md) — Walkthrough script for the Loom demo.

---

## 🤝 Contributing

Pull requests welcome. Please:

1. Run `python -m pytest tests/` before submitting.
2. Add a unit test for new logic in `src/agent/`, `src/monday/`, or `src/utils/`.
3. Keep secrets out of code — every new key needs an entry in `.env.example` and
   `.streamlit/secrets.toml.example`.

---

## 📄 License

MIT. See [LICENSE](LICENSE) if present, or treat as MIT-licensed by default.

---

## ✍️ Credits

Built by [n123tejaswini](https://github.com/n123tejaswini) for Skylark Drones.
Powered by Streamlit, LangChain, Groq, and Google Gemini.
