# GhostQA: GitHub Auto-PR Bridge (PRD)

**Team of 3 | Hackathon Project | Version 1.0**

## 1. Overview

GhostQA is an AI agent swarm that tests a web app, finds bugs, and explains them. The **GitHub Auto-PR Bridge** is the last step. It takes a bug report from the agents, writes the code fix, and opens a ready-to-merge Pull Request (PR) on GitHub automatically.

## 2. Problem

Most AI testing tools only tell you something is broken. A developer still has to find the file, write the fix, and open a PR. That is slow, and developers do not want one more dashboard to check.

## 3. Goal

Turn a found bug into an open PR with no human typing, in about 3 seconds for the GitHub part.

### Success looks like:
- A PR appears on GitHub live during the demo.
- The PR has the right title, labels, reproduction steps, and code diff.
- The demo bug (negative cart total) is fixed by the PR.

## 4. Users

- **Developers**: want fixes inside GitHub, where they already work.
- **Hackathon judges**: want to see real, closed-loop action, not just text on a screen.

## 5. Scope

### In scope
- Take a bug report (JSON) from the AI pipeline
- Create a branch, commit the fixed file, open a PR
- Add labels `bug` and `ghostqa-verified`
- Fill the PR description with summary, root cause, steps, and diff
- A small demo store app with a planted bug

### Out of scope (for now)
- Auto-merging PRs
- Fixing many files in one PR
- Languages beyond the demo app's stack
- Private org setup and team permissions

## 6. How it works (flow)

1. Browser agent tests the app and finds a bug (example: stacking `SAVE1000` makes cart total go to `-500` and checkout returns HTTP 500).
2. Root-cause agent packages a JSON bug report: `id`, `title`, reproduction `steps`, `error` message, `file_path`, `markdown_summary`.
3. Patch agent fetches the broken file from GitHub and asks the coding LLM for a fixed version.
4. The Bridge runs 4 GitHub steps:
   - Create branch `ghostqa/fix-<bug-id>` from the latest `main` commit
   - Commit the fixed file to that branch
   - Open a PR into `main`
   - Add labels and the evidence in the description
5. The PR link is shown in the GhostQA dashboard.

## 7. Functional Requirements

| ID | Requirement | Priority |
|---|---|---|
| F1 | Accept a bug report JSON (`id`, `title`, `steps`, `error`, `file_path`, `markdown_summary`) | Must |
| F2 | Create a new branch from the latest `main` commit | Must |
| F3 | Commit the AI-patched file to the new branch | Must |
| F4 | Open a PR with title `[GhostQA] <title>` | Must |
| F5 | Add labels `bug` and `ghostqa-verified` | Must |
| F6 | PR body has summary, root cause, reproduction steps, and diff | Must |
| F7 | Return the PR URL to the dashboard | Must |
| F8 | Handle errors (branch exists, file not found, token invalid) with a clear message | Should |
| F9 | Skip creating a duplicate PR for the same bug id | Should |
| F10 | Show PR status in the dashboard | Could |

## 8. Tech

- **Language**: Python
- **Library**: PyGithub (or plain `requests`)
- **Auth**: GitHub Personal Access Token in `GITHUB_TOKEN` environment variable (never in code)
- **Key API**: `POST /repos/{owner}/{repo}/pulls`
- **Inputs from the AI pipeline**: bug report JSON and patched file text

## 9. Team Roles

### Member 1: AI Agent Lead
- Builds the Vision-Action browser agent that finds bugs
- Builds the root-cause agent and the patch (coding LLM) agent
- Produces the bug report JSON in the agreed format

### Member 2: Backend and GitHub Bridge Lead
- Builds the Auto-PR Bridge (branch, commit, PR, labels)
- Handles token safety, errors, and duplicate checks
- Connects the AI pipeline output to the Bridge

### Member 3: Frontend, Demo App and Pitch Lead
- Builds the demo store app with the planted bug
- Builds the GhostQA dashboard (run status, bug list, PR link)
- Owns the demo script, slides, and the live stage run

**Shared**: All three agree on the bug report JSON format on Day 1, and all three rehearse the demo.

## 10. Timeline

- **Day 1**: Agree on JSON format, repo setup, GitHub token, roles confirmed
- **Day 2 to 4**: Member 1 builds browser agent. Member 2 builds Bridge with fake bug data. Member 3 builds demo store with the bug.
- **Day 5 to 6**: Member 1 builds root-cause and patch agents. Member 3 builds dashboard.
- **Day 7**: Connect everything end to end
- **Day 8**: Fix bugs, add error handling
- **Day 9**: Full demo rehearsal, record a backup video
- **Day 10**: Final polish and submission

## 11. Risks

| Risk | Fix |
|---|---|
| AI writes a wrong or unsafe patch | Keep PRs unmerged so a human reviews. Test the demo bug many times. |
| GitHub token leaks | Use environment variables, add `.env` to `.gitignore` |
| GitHub API fails or is slow on stage | Pre-record a backup video and keep one PR already open |
| Branch name already exists | Add a short unique suffix to the branch name |
| Live demo bug does not reproduce | Use a fixed, planted bug in the demo app |

## 12. Demo Plan

1. Show the demo store and its bug (negative cart total).
2. Start a GhostQA run. Show the agent finding the bug.
3. Open the GitHub tab and refresh. A new PR appears with labels, steps, and diff.
4. Say the key line: *"Developers live in GitHub, so GhostQA works where they already are."*

## 13. Success Metrics

- PR is created in under 5 seconds after the patch is ready
- 100% of Must requirements work in the demo
- Demo runs end to end 3 times in a row without a fix
