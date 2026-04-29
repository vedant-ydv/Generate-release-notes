# 🚀 Automated Release Notes Generator

> **Gen AI + Agentic AI + DevOps** — Automatically generates polished release notes from Git commit history on every push to `main`.

---

## How It Works

```
Push to main
     │
     ▼
GitHub Actions triggers
     │
     ▼
[Agentic Layer] Fetches commits → classifies each one (feat/fix/docs/chore…)
     │           Filters out noise (chores, style, etc.)
     ▼
[Gen AI Layer]  Sends filtered commits to Claude API
     │           Receives human-readable release notes (Markdown)
     ▼
[DevOps Layer]  Creates a draft GitHub Release with the notes
                Uploads RELEASE_NOTES.md as a workflow artifact
```

---

## Project Structure

```
release-notes-generator/
├── .github/
│   └── workflows/
│       └── release-notes.yml   ← GitHub Actions pipeline
├── scripts/
│   └── generate_release_notes.py  ← Main Python script
├── requirements.txt
├── .env.example                ← Template for local secrets
├── .gitignore
└── README.md
```

---

## ✅ Step-by-Step Setup Guide

### Prerequisites
- [VS Code](https://code.visualstudio.com/) installed
- [Git](https://git-scm.com/) installed
- [Python 3.10+](https://www.python.org/downloads/) installed
- A [GitHub](https://github.com/) account
- An [Anthropic API key](https://console.anthropic.com/settings/keys)

---

### Step 1 — Open the Project in VS Code

1. Open VS Code.
2. Press `Ctrl+K Ctrl+O` (Windows/Linux) or `Cmd+K Cmd+O` (Mac).
3. Select the `release-notes-generator` folder you downloaded.

---

### Step 2 — Set Up a Python Virtual Environment

Open the VS Code **Terminal** (`Ctrl+`` ` ```) and run:

```bash
# Create a virtual environment
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# Mac / Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### Step 3 — Configure Your Secrets Locally

```bash
# Copy the example env file
cp .env.example .env
```

Open `.env` in VS Code and fill in:

| Variable | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/settings/keys |
| `GITHUB_TOKEN` | https://github.com/settings/tokens → New token → select `repo` scope |
| `GITHUB_REPOSITORY` | `your-username/your-repo-name` |

> ⚠️ **Never commit `.env` to Git** — it's already in `.gitignore`.

---

### Step 4 — Test Locally (Optional but Recommended)

With your virtual environment active:

```bash
# Load env vars (Mac/Linux)
export $(grep -v '^#' .env | xargs)

# Windows PowerShell
Get-Content .env | ForEach-Object {
  if ($_ -notmatch '^#' -and $_ -match '=') {
    $k, $v = $_ -split '=', 2
    [System.Environment]::SetEnvironmentVariable($k, $v)
  }
}

# Run the script
python scripts/generate_release_notes.py
```

You should see colored output and a `RELEASE_NOTES.md` file created.

---

### Step 5 — Create a GitHub Repository

1. Go to https://github.com/new
2. Name it (e.g. `release-notes-generator`)
3. Keep it **Public** or **Private** — both work
4. **Do NOT** initialize with README (you already have files)
5. Click **Create repository**

---

### Step 6 — Push the Project to GitHub

In VS Code Terminal:

```bash
# Initialize git (if not already done)
git init

# Stage all files
git add .

# First commit
git commit -m "feat: initial project setup — automated release notes generator"

# Connect to your GitHub repo (replace URL with yours from Step 5)
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git

# Push to main
git branch -M main
git push -u origin main
```

---

### Step 7 — Add Secrets to GitHub Actions

The pipeline needs your Anthropic API key at runtime.

1. Go to your repo on GitHub
2. Click **Settings** → **Secrets and variables** → **Actions**
3. Click **New repository secret**
4. Add:

| Name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | your Anthropic key |

> `GITHUB_TOKEN` is **automatically provided** by GitHub Actions — you don't need to add it.

---

### Step 8 — Trigger the Pipeline

The pipeline runs **automatically on every push to `main`**.

Make a test commit:

```bash
echo "# Test" >> TEST.md
git add TEST.md
git commit -m "feat: add test file to trigger pipeline"
git push
```

Then go to your repo → **Actions** tab → watch it run! 🎉

---

### Step 9 — View Your Release Notes

After the workflow completes:
- Go to **Releases** on your repo page — you'll see a **Draft release** with AI-generated notes.
- Or download `RELEASE_NOTES.md` from the **Actions** run → **Artifacts** section.

---

## Conventional Commits (Recommended)

For best results, use [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add user authentication
fix: resolve null pointer in login flow
docs: update API reference
chore: bump dependencies        ← filtered out
style: fix indentation          ← filtered out
perf: optimize database queries
feat!: redesign API (breaking change)
```

Commits prefixed with `feat`, `fix`, `docs`, `perf`, or `breaking` are included. All others (`chore`, `style`, `test`, `ci`, `build`, `refactor`) are filtered out by the agentic layer.

---

## Local Development Tips (VS Code)

- Install the **Python** extension for IntelliSense
- Install **GitLens** for a better git experience
- Use `Ctrl+Shift+P` → `Python: Select Interpreter` → choose your `venv`
- The integrated terminal (`Ctrl+`` ` ``) runs commands in the project root automatically

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: requests` | Run `pip install -r requirements.txt` with venv active |
| `No commits to process` | Make sure you have commits; run `git log` to check |
| `401 Unauthorized` from Anthropic | Check your `ANTHROPIC_API_KEY` in `.env` |
| GitHub release not created locally | Expected — `GITHUB_TOKEN` only works in CI or with a PAT set in `.env` |
| Workflow doesn't trigger | Make sure you pushed to `main` (not `master`) |
