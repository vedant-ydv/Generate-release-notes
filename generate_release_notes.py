"""
Automated Release Notes Generator with Intelligent Commit Filtering
Uses Agentic AI to classify commits and Gen AI to generate release notes.
"""

import os
import re
import sys
import json
import subprocess
from datetime import datetime

import requests

# ─── Configuration ────────────────────────────────────────────────────────────

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "")  # e.g. "owner/repo"
GITHUB_REF_NAME = os.environ.get("GITHUB_REF_NAME", "main")   # branch or tag name

# Conventional commit prefixes → category
COMMIT_CATEGORY_MAP = {
    "feat":     "feature",
    "fix":      "fix",
    "docs":     "docs",
    "perf":     "perf",
    "refactor": "refactor",
    "test":     "test",
    "build":    "build",
    "ci":       "ci",
    "chore":    "chore",
    "style":    "style",
    "revert":   "revert",
    "breaking": "breaking",
    "BREAKING CHANGE": "breaking",
}

# Only these categories appear in release notes
INCLUDE_CATEGORIES = {"feature", "fix", "docs", "perf", "breaking"}


# ─── Step 1: Fetch Git Commits ─────────────────────────────────────────────────

def get_commits_since_last_tag() -> list[dict]:
    """Return a list of commits since the last git tag (or all commits if no tag)."""
    try:
        last_tag = subprocess.check_output(
            ["git", "describe", "--tags", "--abbrev=0", "HEAD^"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        commit_range = f"{last_tag}..HEAD"
        print(f"📌 Comparing commits from {last_tag} to HEAD")
    except subprocess.CalledProcessError:
        commit_range = "HEAD"
        print("📌 No previous tag found — using all commits")

    raw = subprocess.check_output(
        ["git", "log", commit_range, "--pretty=format:%H|||%s|||%an|||%ad", "--date=short"],
        text=True,
    ).strip()

    if not raw:
        return []

    commits = []
    for line in raw.splitlines():
        parts = line.split("|||")
        if len(parts) == 4:
            commits.append({
                "hash":    parts[0][:8],
                "message": parts[1].strip(),
                "author":  parts[2].strip(),
                "date":    parts[3].strip(),
            })
    return commits


# ─── Step 2: Agentic Commit Classifier ─────────────────────────────────────────

def classify_commit(message: str) -> str:
    """
    Agentic layer: classify a commit into a category.
    First tries fast rule-based regex; falls back to LLM classification.
    """
    # Rule-based fast path (conventional commits)
    pattern = r"^(\w+)(\(.+\))?(!)?:"
    match = re.match(pattern, message.lower())
    if match:
        prefix = match.group(1)
        has_breaking = match.group(3) == "!"
        if has_breaking or "breaking change" in message.lower():
            return "breaking"
        return COMMIT_CATEGORY_MAP.get(prefix, "other")

    # LLM fallback for non-conventional messages
    groq_api_key = os.environ.get("GROQ_API_KEY", "")  # FIX 1: read locally to avoid scope issues
    if not groq_api_key:
        return "other"

    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {groq_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama3-8b-8192",
                "max_tokens": 20,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You classify git commit messages. "
                            "Reply with exactly ONE word from: "
                            "feature, fix, docs, perf, breaking, refactor, test, build, ci, chore, style, other"
                        ),
                    },
                    {"role": "user", "content": f"Classify: {message}"},
                ],
            },
            timeout=15,
        )
        resp.raise_for_status()
        label = resp.json()["choices"][0]["message"]["content"].strip().lower()
        return label if label in COMMIT_CATEGORY_MAP.values() else "other"
    except Exception as e:
        print(f"  ⚠️  LLM classification failed for '{message[:40]}': {e}")
        return "other"


def filter_commits(commits: list[dict]) -> dict[str, list[dict]]:
    """Classify every commit and keep only the relevant categories."""
    categorized: dict[str, list[dict]] = {cat: [] for cat in INCLUDE_CATEGORIES}

    for commit in commits:
        category = classify_commit(commit["message"])
        commit["category"] = category
        print(f"  [{category:10s}] {commit['hash']} – {commit['message'][:60]}")
        if category in INCLUDE_CATEGORIES:
            categorized[category].append(commit)

    return categorized


# ─── Step 3: Gen AI — Generate Release Notes ──────────────────────────────────

def build_commit_summary(categorized: dict[str, list[dict]]) -> str:
    """Build a plain-text summary of categorized commits for the LLM prompt."""
    lines = []
    for cat, commits in categorized.items():
        if commits:
            lines.append(f"\n{cat.upper()}:")
            for c in commits:
                lines.append(f"  - [{c['hash']}] {c['message']} (by {c['author']} on {c['date']})")
    return "\n".join(lines) if lines else "No significant changes found."


def generate_release_notes(categorized: dict[str, list[dict]], version: str) -> str:
    """Call the LLM to generate polished, human-readable release notes."""
    commit_summary = build_commit_summary(categorized)

    total = sum(len(v) for v in categorized.values())
    if total == 0:
        return f"## Release {version}\n\nNo significant changes in this release.\n"

    groq_api_key = os.environ.get("GROQ_API_KEY", "")  # FIX 2: read locally, removed ANTHROPIC_API_KEY reference
    if not groq_api_key:
        # Fallback: plain markdown without LLM
        return _fallback_release_notes(categorized, version)

    prompt = f"""You are a technical writer generating GitHub release notes.

Version: {version}
Date: {datetime.utcnow().strftime('%Y-%m-%d')}

Commits to include:
{commit_summary}

Write clean, professional GitHub release notes in Markdown with these sections (only include non-empty ones):
- ## 🚀 What's New  (for features)
- ## 🐛 Bug Fixes   (for fixes)
- ## ⚡ Performance  (for perf)
- ## 📚 Documentation (for docs)
- ## ⚠️ Breaking Changes (for breaking — always put first if present)

Rules:
- Start with a one-sentence summary of the release
- Group commits under the correct section
- Rewrite commit messages to be user-friendly (no jargon)
- Use bullet points
- Keep it concise but complete
- End with a thank-you line to contributors
"""

    # FIX 3: use Groq endpoint instead of Anthropic
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {groq_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": "llama-3.3-70b-versatile",
            "max_tokens": 1000,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _fallback_release_notes(categorized: dict[str, list[dict]], version: str) -> str:
    """Simple Markdown fallback when no API key is set."""
    section_titles = {
        "breaking": "⚠️ Breaking Changes",
        "feature":  "🚀 What's New",
        "fix":      "🐛 Bug Fixes",
        "perf":     "⚡ Performance",
        "docs":     "📚 Documentation",
    }
    lines = [f"## Release {version}\n", f"*{datetime.utcnow().strftime('%Y-%m-%d')}*\n"]
    for cat in ["breaking", "feature", "fix", "perf", "docs"]:
        commits = categorized.get(cat, [])
        if commits:
            lines.append(f"\n### {section_titles[cat]}")
            for c in commits:
                lines.append(f"- {c['message']} ([{c['hash']}])")
    return "\n".join(lines)


# ─── Step 4: Publish to GitHub Release ────────────────────────────────────────

def create_github_release(version: str, notes: str, draft: bool = True) -> str:
    """Create a GitHub release with the generated notes."""
    if not GITHUB_TOKEN or not GITHUB_REPOSITORY:
        print("⚠️  GITHUB_TOKEN or GITHUB_REPOSITORY not set — skipping GitHub release creation.")
        return ""

    url = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases"
    payload = {
        "tag_name":         version,
        "target_commitish": GITHUB_REF_NAME,
        "name":             f"Release {version}",
        "body":             notes,
        "draft":            draft,
        "prerelease":       False,
    }
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept":        "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    release_url = resp.json().get("html_url", "")
    print(f"✅ GitHub release created: {release_url}")
    return release_url


# ─── Main ──────────────────────────────────────────────────────────────────────

def main():
    version = os.environ.get("RELEASE_VERSION") or f"v{datetime.utcnow().strftime('%Y.%m.%d')}"
    print(f"\n🚀 Automated Release Notes Generator")
    print(f"   Version : {version}")
    print(f"   Repo    : {GITHUB_REPOSITORY or '(local)'}")
    print("=" * 60)

    # Step 1 — Fetch commits
    print("\n📥 Fetching commits...")
    commits = get_commits_since_last_tag()
    print(f"   Found {len(commits)} commits")

    if not commits:
        print("ℹ️  No commits to process. Exiting.")
        sys.exit(0)

    # Step 2 — Agentic classification
    print("\n🤖 Classifying commits (agentic layer)...")
    categorized = filter_commits(commits)
    total_included = sum(len(v) for v in categorized.values())
    print(f"\n   ✅ {total_included}/{len(commits)} commits selected for release notes")

    # Step 3 — Gen AI summarization
    print("\n✍️  Generating release notes (Gen AI)...")
    notes = generate_release_notes(categorized, version)

    # Save to file
    output_path = "RELEASE_NOTES.md"
    with open(output_path, "w") as f:
        f.write(notes)
    print(f"\n📄 Release notes saved to {output_path}")
    print("\n" + "─" * 60)
    print(notes)
    print("─" * 60)

    # Step 4 — Publish
    print("\n📤 Publishing to GitHub...")
    create_github_release(version, notes, draft=True)

    print("\n✅ Done!\n")


if __name__ == "__main__":
    main()