# GhostQA — GitHub Auto-PR Bridge

GhostQA is an AI agent swarm that tests a web application, identifies bugs and their root causes, generates a code patch, and automatically opens a ready-to-review Pull Request on GitHub with reproduction steps, labels (`bug`, `ghostqa-verified`), and the code diff.

## Repository Structure

```text
ghostqa/
├── schemas/
│   └── bug_report.json          # Shared JSON contract across agents, bridge, and dashboard
├── agents/                      # Member 1: browser, root-cause, patch agents & pipeline
├── bridge/                      # Member 2: GitHub Auto-PR Bridge
├── demo-app/                    # Member 3: Node/Express demo store with planted bug
├── dashboard/                   # Member 3: Flask UI to run & track GhostQA
├── tests/                       # Automated tests
└── docs/
    ├── PRD.md                   # Product Requirements Document
    └── demo-script.md           # Live stage demo script
```

## Setup & Run Instructions

### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your credentials (never commit `.env`):
```bash
cp .env.example .env
```
Required variables:
- `GITHUB_TOKEN`: GitHub Personal Access Token with `repo` scope
- `LLM_API_KEY`: API key for the agent LLM
- `TARGET_REPO`: `owner/repo` (e.g. `Rakesh934622/autoheal`)

### 2. Start the Demo Store App (`demo-app/`)
Requires Node.js 18+:
```bash
cd demo-app
npm install
npm start
```
The store runs at `http://localhost:3000`.
- **Reproduce the planted bug manually:** Add `T-shirt (Rs 500)` to cart, apply coupon `SAVE1000` (can be stacked), observe negative total (`Rs -500` / `Rs -1500`), and click **Checkout** to trigger `HTTP 500: Cannot charge negative amount`.

### 3. Start the GhostQA Dashboard (`dashboard/`)
Requires Python 3.10+:
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python dashboard/app.py
```
The dashboard runs at `http://localhost:5000`.
- Enter the target App URL (`http://localhost:3000`) and GitHub Repo (`owner/repo`), then click **Start Run** to watch live pipeline steps (`Testing`, `Root cause`, `Patch`, `PR created`), inspect the bug card, and open the generated PR.
- If `agents/pipeline.py` is not connected yet, enable **Demo Simulation Mode** in the dashboard to preview the end-to-end UI flow.

## Documentation
- [Product Requirements Document](docs/PRD.md)
- [Live Stage Demo Script](docs/demo-script.md)
