"""Reject local pushes to the GitHub main branch that reference closed issues."""

import json
import os
import re
import subprocess
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from issue_changes import ZERO_SHA, attributed_commits


def github_repository(remote_url):
    ssh_prefix = "git@github.com:"
    if remote_url.lower().startswith(ssh_prefix):
        path = remote_url[len(ssh_prefix):]
    else:
        url = urlsplit(remote_url)
        if url.scheme not in ("http", "https", "ssh") or url.hostname not in ("github.com", "ssh.github.com"):
            return None
        path = url.path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    return path if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", path) else None


def github_token():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        return token

    # Git for Windows can reuse a GitHub login stored in Git Credential Manager.
    try:
        credential = subprocess.run(
            ("git", "credential-manager", "get"),
            input=b"protocol=https\nhost=github.com\n\n",
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5,
            env=dict(os.environ, GCM_INTERACTIVE="0", GCM_TRACE_SECRETS="0"),
        )
    except subprocess.TimeoutExpired:
        return None
    if credential.returncode == 0:
        for line in credential.stdout.splitlines():
            if line.startswith(b"password="):
                return line.partition(b"=")[2].decode("utf-8")
    return None


def get_issue(repository, number, token):
    url = f"https://api.github.com/repos/{repository}/issues/{number}"
    request = Request(url, headers={"Accept": "application/vnd.github+json"})
    if token:
        request.add_unredirected_header("Authorization", "Bearer " + token)
    with urlopen(request, timeout=10) as response:
        issue = json.load(response)
    if not isinstance(issue, dict):
        raise ValueError("Invalid GitHub issue response")
    return issue


def check_push(remote_name, remote_url, updates):
    repository = github_repository(remote_url) if remote_name == "origin" else None
    if not repository:
        return 0

    issues = {}
    try:
        for update in updates:
            _, after, remote_ref, before = update.split()
            if remote_ref == "refs/heads/main" and after != ZERO_SHA:
                issues.update(attributed_commits(before, after, repository))
    except (ValueError, subprocess.CalledProcessError):
        print("Push 已拦截。无法读取待推送的提交，请检查本地分支与 origin/main。", file=sys.stderr)
        return 1
    if not issues:
        return 0

    token = github_token()
    problems = []
    for number, commits in sorted(issues.items()):
        link = f"https://github.com/{repository}/issues/{number}"
        try:
            issue = get_issue(repository, number, token)
        except HTTPError as error:
            problems.append(f"无法验证 Issue #{number}（HTTP {error.code}）。请确认编号和 GitHub Issues 读取权限。{link}")
            continue
        except (OSError, ValueError):
            problems.append(f"无法验证 Issue #{number}。请检查 GitHub 连接。{link}")
            continue

        if "pull_request" in issue:
            continue
        state = issue.get("state")
        if state == "closed":
            shas = ", ".join(sha[:7] for sha in commits)
            problems.append(f"Issue #{number} 已关闭，关联提交 {shas}。{link}")
        elif state != "open":
            problems.append(f"无法确认 Issue #{number} 的状态。{link}")

    if problems:
        print("Push 已拦截：\n" + "\n".join(problems), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(check_push(sys.argv[1], sys.argv[2], sys.stdin))
