"""Report upstream changes separately from the deterministic dependency check."""

import json
import os
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def fetch(repo):
    request = Request(
        f"https://api.github.com/repos/{repo}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "best-sandbox-dependency-review",
        },
    )
    if token := os.getenv("GITHUB_TOKEN"):
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def review(items, today, lookup=fetch):
    repos = {}
    for item in items.values():
        repos.setdefault(item["repo"], set()).add(item["tier"])
    print("### Direct dependency review\n")
    print("| Upstream | Stars | Last push (UTC) | Review |")
    print("|---|---:|---|---|")
    unavailable = flagged = 0
    rate_limited = False
    for repo, tiers in sorted(repos.items()):
        link = f"[{repo}](https://github.com/{repo})"
        if rate_limited:
            unavailable += 1
            print(f"| {link} | — | — | unavailable (rate limited) |")
            continue
        problems = []
        try:
            data = lookup(repo)
            stars = int(data["stargazers_count"])
            pushed = date.fromisoformat(data["pushed_at"][:10])
            if data["archived"]:
                problems.append("archived")
            if data["disabled"]:
                problems.append("disabled")
            if (today - pushed).days >= 365:
                problems.append("no push in 365 days")
            if ("P1" in tiers and stars < 10000) or ("P3" in tiers and stars < 5000):
                problems.append("below reviewed star threshold")
        except (OSError, KeyError, ValueError, TypeError) as exc:
            unavailable += 1
            if isinstance(exc, HTTPError):
                rate_limited = exc.code == 429 or (
                    exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0"
                )
            reason = (
                f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            )
            print(f"| {link} | — | — | unavailable ({reason}) |")
            continue
        if problems:
            flagged += 1
        print(f"| {link} | {stars} | {pushed} | {', '.join(problems) or 'OK'} |")
    print(f"\n{len(repos)} upstreams, {flagged} flagged, {unavailable} unavailable.")
    return 2 if unavailable else int(bool(flagged))


if __name__ == "__main__":
    from check_dependencies import reviewed

    policy = tomllib.loads(Path(__file__).with_name("dependencies.toml").read_text())
    reviewed(policy)
    raise SystemExit(review(policy["review"], datetime.now(UTC).date()))
