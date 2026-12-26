#!/usr/bin/env python3
"""Refresh the public repository and activity sections in the profile README."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.getenv("GITHUB_USERNAME", "YandzThirsty")
TOKEN = os.getenv("GITHUB_TOKEN")
README = Path("README.md")


def github_get(endpoint: str):
    url = f"https://api.github.com{endpoint}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "YandzThirsty-Profile-README-Updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def replace_section(document: str, name: str, content: str) -> str:
    start = f"<!-- {name}:START -->"
    end = f"<!-- {name}:END -->"
    if start not in document or end not in document:
        raise ValueError(f"Missing markers for {name}")
    before, remainder = document.split(start, 1)
    _, after = remainder.split(end, 1)
    return f"{before}{start}\n{content.strip()}\n{end}{after}"


def safe_text(value: str | None, fallback: str = "No description provided.") -> str:
    if not value:
        value = fallback
    return value.replace("\r", " ").replace("\n", " ").replace("|", "&#124;").strip()


def render_repositories(repositories: list[dict]) -> str:
    own_repos = [
        repo for repo in repositories
        if not repo.get("fork") and repo.get("name") != USERNAME
    ]
    own_repos.sort(key=lambda item: item.get("pushed_at") or "", reverse=True)
    selected = own_repos[:5]
    if not selected:
        return "_No public repositories found yet. New public projects will appear here automatically._"

    lines = [
        "| Repository | Description | Language | Stars | Last push (UTC) |",
        "|---|---|---:|---:|---|",
    ]
    for repo in selected:
        name = safe_text(repo["name"])
        description = safe_text(repo.get("description"), "No description yet.")
        language = safe_text(repo.get("language"), "—")
        pushed = repo.get("pushed_at")
        pushed_label = pushed[:10] if pushed else "—"
        lines.append(
            f"| [{name}]({repo['html_url']}) | {description} | {language} | "
            f"{repo.get('stargazers_count', 0)} | {pushed_label} |"
        )
    return "\n".join(lines)


def render_activity(events: list[dict]) -> str:
    lines = []
    for event in events:
        event_type = event.get("type", "Activity").replace("Event", "")
        repo = event.get("repo", {}).get("name", "")
        created = event.get("created_at", "")
        date_label = created[:10] if created else "recently"
        repo_label = f"[{repo}](https://github.com/{repo})" if repo else "GitHub"
        summary = {
            "Push": "Pushed code to",
            "Create": "Created a branch or repository in",
            "PullRequest": "Updated a pull request in",
            "Issues": "Updated an issue in",
            "Watch": "Starred",
            "Fork": "Forked",
            "Release": "Published a release in",
        }.get(event_type, f"{event_type} in")
        lines.append(f"- **{date_label}** — {summary} {repo_label}.")
        if len(lines) == 5:
            break
    return "\n".join(lines) if lines else "_No recent public activity available yet._"


def main() -> int:
    if not README.exists():
        print("README.md not found.", file=sys.stderr)
        return 1

    try:
        repos = github_get(f"/users/{USERNAME}/repos?per_page=100&sort=pushed&type=owner")
        events = github_get(f"/users/{USERNAME}/events/public?per_page=30")
        document = README.read_text(encoding="utf-8")
        document = replace_section(document, "RECENT_REPOS", render_repositories(repos))
        document = replace_section(document, "RECENT_ACTIVITY", render_activity(events))
        README.write_text(document, encoding="utf-8")
        print(f"Updated profile sections at {datetime.now(timezone.utc).isoformat()}")
        return 0
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"GitHub API/profile update failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
