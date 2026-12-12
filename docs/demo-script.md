# GhostQA Live Stage Demo Script

**Presenter:** Member 3 (Frontend, Demo App & Pitch Lead)  
**Target Duration:** ~2 minutes 30 seconds

---

## Pre-Stage Checklist (10 minutes before presenting)

1. Confirm `.env` has valid `GITHUB_TOKEN`, `LLM_API_KEY`, and `TARGET_REPO=Rakesh934622/autoheal`.
2. Start the Demo Store in Terminal 1:
   ```bash
   cd demo-app
   npm start
   ```
   Verify `http://localhost:3000` loads and click **Reset** if needed.
3. Start the GhostQA Dashboard in Terminal 2:
   ```bash
   .venv\Scripts\python dashboard\app.py
   ```
   Verify `http://localhost:5000` loads.
4. Open 3 browser tabs side by side (in order):
   - **Tab 1:** `http://localhost:3000` (GhostQA Demo Store)
   - **Tab 2:** `http://localhost:5000` (GhostQA Dashboard)
   - **Tab 3:** `https://github.com/Rakesh934622/autoheal/pulls` (GitHub Pull Requests)
5. Confirm there is no stale `ghostqa/fix-*` branch blocking a fresh PR (and keep the pre-recorded backup video ready locally).

---

## Live Demo Walkthrough

### Step 1: Hook & Problem (0:00 – 0:25)
- **Screen:** Slide 1 or Tab 1 (`http://localhost:3000`).
- **Say:**
  > "Most AI testing tools stop at telling you something is broken—and leave developers with another dashboard to check, a file to hunt down, and a PR to write. GhostQA closes that loop automatically."

### Step 2: Show the Demo Store Bug (0:25 – 0:55)
- **Screen:** Tab 1 (`http://localhost:3000`).
- **Clicks:**
  1. Click **Add to Cart** on **T-shirt (Rs 500)**.
  2. Type `SAVE1000` in the coupon box and click **Apply**.
  3. Point out the **Total** drops to **`Rs -500`** (or click **Apply** again to show stacking to **`Rs -1500`**).
  4. Click **Checkout** and point out the red error banner: **`HTTP 500: Cannot charge negative amount`**.
  5. Click **Reset** so the cart is clean for the agent.
- **Say:**
  > "Here's a simple store app with a real checkout bug: applying `SAVE1000` drives the total negative, and checkout crashes with HTTP 500."

### Step 3: Trigger GhostQA Run (0:55 – 1:40)
- **Screen:** Switch to Tab 2 (`http://localhost:5000`).
- **Clicks:**
  1. Verify **App URL** is `http://localhost:3000` and **GitHub Repository** is `Rakesh934622/autoheal`.
  2. Click **Start Run**.
- **Narrate live steps as they turn green:**
  - **Testing:** *"Our browser agent navigates the live store and reproduces the negative total and HTTP 500."*
  - **Root cause:** *"The root-cause agent isolates `demo-app/src/controllers/cartController.js` and structures the bug report JSON."*
  - **Patch:** *"Our coding agent fetches the broken file from GitHub and generates a minimal fix."*
  - **PR created:** *"And the GitHub Auto-PR Bridge creates the branch, commits the patch, and opens the PR in seconds."*
- **Point out:** The Bug Card and the green **Open Pull Request on GitHub →** button.

### Step 4: Reveal the Live GitHub PR (1:40 – 2:15)
- **Screen:** Click **Open Pull Request on GitHub →** (or switch to Tab 3 and refresh).
- **Show judges:**
  - Title: `[GhostQA] ...`
  - Labels: `bug` and `ghostqa-verified`
  - PR Body: summary, root cause, reproduction steps
  - **Files changed** tab: clean diff in `demo-app/src/controllers/cartController.js`
- **Say the key line:**
  > "**Developers live in GitHub, so GhostQA works where they already are.**"

### Step 5: Close (2:15 – 2:30)
- **Say:**
  > "No human typing, PRs kept unmerged for safe human review, and end-to-end from broken checkout to review-ready PR in seconds. Thank you!"

---

## Backup Plan (if GitHub API or Wi-Fi stalls on stage)
1. Switch smoothly to the pre-recorded end-to-end video, **or**
2. Show the already-open GhostQA PR in Tab 3 and toggle **Demo Simulation Mode** in Tab 2 to demonstrate the live dashboard flow.
