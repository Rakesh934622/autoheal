# GhostQA — GitHub Auto-PR Bridge

GhostQA is an AI agent swarm that tests a web application, identifies bugs and their root causes, generates a code patch, and automatically opens a ready-to-review Pull Request on GitHub with reproduction steps, labels, and the code diff.

## Quick Start

1. Copy `.env.example` to `.env` and fill in `GITHUB_TOKEN`, `LLM_API_KEY`, and `TARGET_REPO`.
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Start the demo store app:
   ```bash
   cd demo-app
   npm install
   npm start
   ```
4. Start the GhostQA dashboard:
   ```bash
   python dashboard/app.py
   ```
