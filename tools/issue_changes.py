"""Publish and pin Git change summaries on GitHub Issue closure."""

import hashlib
import html
import json
import os
import re
import subprocess
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from unicodedata import category, east_asian_width
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SHA = r"[0-9a-f]{40}"
ZERO_SHA = "0" * 40
CLOSE_MARKER = "<!-- issue-changes:closed -->"
COMMENT_BYTES = 55_000
STATUS_MARKS = {"A": ("🟢", "新增"), "M": ("🟡", "修改"), "D": ("🔴", "删除")}
STATUS_LABELS = {status: " ".join(mark) for status, mark in STATUS_MARKS.items()}
TREE_FENCE = "```text\n"


def git(*args, data=None):
    return subprocess.run(
        ("git", *args), input=data, stdout=subprocess.PIPE, check=True
    ).stdout


def decode(data):
    return data.decode("utf-8", errors="replace")


@lru_cache(maxsize=None)
def ensure_commit(sha):
    if not re.fullmatch(SHA, sha):
        raise ValueError("Invalid Git commit ID")
    exists = subprocess.run(
        ("git", "cat-file", "-e", sha + "^{commit}"), stderr=subprocess.DEVNULL
    )
    if exists.returncode:
        git("fetch", "--no-tags", "origin", sha)


@lru_cache(maxsize=None)
def attributed_commits(before, after, repository):
    ensure_commit(after)
    revisions = [after]
    if before != ZERO_SHA:
        ensure_commit(before)
        revisions.append("^" + before)
    log = git("log", "-z", "--reverse", "--topo-order", "--format=%H%x00%s%x00%B", *revisions)
    fields = decode(log).split("\0")
    reference = re.compile(
        rf"(?<![\w/#-])(?:{re.escape(repository)})?#([1-9]\d{{0,9}})\b", re.IGNORECASE
    )
    issues = defaultdict(dict)
    for sha, subject, message in zip(fields[0::3], fields[1::3], fields[2::3]):
        numbers = {int(number) for number in reference.findall(message)}
        for number in numbers:
            issues[number][sha] = subject
    return issues


@lru_cache(maxsize=None)
def empty_tree():
    return decode(git("hash-object", "-t", "tree", "--stdin", data=b"")).strip()


@lru_cache(maxsize=None)
def commit_parents(sha):
    return decode(git("rev-list", "--parents", "-n", "1", sha)).split()[1:]


@lru_cache(maxsize=None)
def diff_args(sha):
    parents = commit_parents(sha)
    return (
        "--attr-source=" + sha, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
        parents[0] if parents else empty_tree(), sha,
    )


@lru_cache(maxsize=None)
def blob_size(oid):
    return 0 if oid == ZERO_SHA else int(git("cat-file", "-s", oid))


@lru_cache(maxsize=None)
def file_changes(sha):
    args = diff_args(sha)
    counts = {}
    for entry in git(*args, "--numstat", "-z").split(b"\0")[:-1]:
        additions, deletions, path = entry.split(b"\t", 2)
        counts[path] = additions, deletions

    raw = git(*args, "--raw", "--no-abbrev", "-z").split(b"\0")
    changes = []
    for metadata, path in zip(raw[0::2], raw[1::2]):
        additions, deletions = counts[path]
        filename = decode(path)
        _, _, old_oid, new_oid, status = decode(metadata).split()
        if status not in STATUS_LABELS:
            status = "M"
        if additions == b"-" or filename.lower().endswith(".svg"):
            changes.append((filename, status, "bytes", blob_size(old_oid), blob_size(new_oid)))
        else:
            changes.append((filename, status, "text", int(additions), int(deletions)))
    return changes


def line_counts(added, removed):
    counts = []
    if added:
        counts.append(f"+{added:,}")
    if removed:
        counts.append(f"−{removed:,}")
    return (" / ".join(counts) or "0") + " 行"


def tree_rows(tree, indent=""):
    names = sorted(tree, key=lambda name: (not name.endswith("/"), name.casefold(), name))
    for index, name in enumerate(names):
        last = index == len(names) - 1
        branch = "└── " if last else "├── "
        escaped = json.dumps(name, ensure_ascii=False)[1:-1]
        label = indent + branch + escaped
        if name.endswith("/"):
            yield label, None
            yield from tree_rows(tree[name], indent + ("    " if last else "│   "))
        else:
            yield label, tree[name]


def label_width(label):
    return sum(
        2 if east_asian_width(character) in ("F", "W") else 1
        for character in label
        if category(character) not in ("Mn", "Me", "Cf")
    )


def file_tree(entries):
    tree = {}
    for path, description in entries.items():
        *directories, filename = path.split("/")
        node = tree
        for directory in directories:
            node = node.setdefault(directory + "/", {})
        node[filename] = description

    rows = [(label, description, label_width(label)) for label, description in tree_rows(tree)]
    status_column = max((width for _, description, width in rows if description is not None), default=0) + 2
    lines = []
    for label, description, width in rows:
        if description is not None:
            label += " " * (status_column - width) + description
        lines.append(label)
    return TREE_FENCE + ".\n" + "\n".join(lines) + "\n```"


class GitHub:
    def __init__(self):
        self.repository = os.environ["GITHUB_REPOSITORY"]
        self.api = os.environ["GITHUB_API_URL"] + "/repos/" + self.repository
        self.web = os.environ["GITHUB_SERVER_URL"] + "/" + self.repository
        self.run_url = self.web + "/actions/runs/" + os.environ["GITHUB_RUN_ID"]
        self.token = os.environ["GH_TOKEN"]

    def request(self, path, method="GET", body=None):
        request = Request(self.api + path, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + self.token,
            "Content-Type": "application/json",
        }, method=method, data=json.dumps(body).encode() if body is not None else None)
        with urlopen(request, timeout=30) as response:
            if response.status == 204:
                return None
            return json.load(response)

    def comments(self, issue):
        page = 1
        while True:
            batch = self.request(f"/issues/{issue}/comments?per_page=100&page={page}")
            yield from (comment for comment in batch if comment["user"]["login"] == "github-actions[bot]")
            if len(batch) < 100:
                break
            page += 1

    def summaries(self, issue):
        return [comment for comment in self.comments(issue) if comment["body"].startswith(CLOSE_MARKER + "\n")]

    def publish_summary(self, issue, prefix, heading, sections):
        footer = f"\n\n[查看本次 Action 报告]({self.run_url})"
        body = limited_markdown(prefix + heading, sections, footer, COMMENT_BYTES)

        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            remaining = max(0, 950_000 - output.tell())
            if remaining > 250:
                output.write(limited_markdown(heading, sections, "", remaining) + "\n\n")
        return self.request(f"/issues/{issue}/comments", "POST", {"body": body})


def limited_markdown(heading, sections, footer, limit):
    notice = "\n\n受长度限制，仅显示部分记录。其余内容可从本次 Action 报告查看。"
    remaining = limit - len((heading + footer + notice).encode())
    output = [heading]
    for section in sections:
        size = len(section.encode()) + 2
        if size > remaining:
            if section.startswith(TREE_FENCE):
                # End the code fence even when only part of a large tree fits.
                available = remaining - len(("\n\n" + TREE_FENCE + "```").encode())
                lines = []
                for line in section.split("\n")[1:-1]:
                    available -= len(line.encode()) + 1
                    if available < 0:
                        break
                    lines.append(line + "\n")
                if len(lines) > 1:
                    output.append("\n\n" + TREE_FENCE + "".join(lines) + "```")
            output.append(notice)
            break
        remaining -= size
        output.append("\n\n" + section)
    return "".join(output) + footer


def combined_diff_url(github, commits):
    selected = set(commits)
    first_parents = {parent for sha in selected for parent in commit_parents(sha)[:1]}
    bases = first_parents - selected
    tips = selected - first_parents
    if len(bases) != 1 or len(tips) != 1:
        return None

    base = bases.pop()
    tip = tips.pop()
    # A merge can bring in commits between these endpoints that belong to other issues.
    revision_range = f"{base}..{tip}"
    reachable = git("rev-list", f"--max-count={len(selected) + 1}", revision_range)
    if set(decode(reachable).split()) == selected:
        return f"{github.web}/compare/{revision_range}"
    return None


def publish_new_summary(github, issue, prefix, commits):
    totals = defaultdict(lambda: [0, 0])
    statuses = defaultdict(set)
    for sha in commits:
        for path, status, kind, old, new in file_changes(sha):
            total = totals[path, kind]
            total[0] += old if kind == "text" else new - old
            total[1] += new if kind == "text" else 0
            statuses[path].add(status)

    heading = (
        f"### 关闭汇总 · #{issue}\n\n"
        f"{len(commits)} 个关联提交，{len(statuses)} 个文件。"
    )
    sections = []
    if not commits:
        sections.append("主干上暂无关联提交。")
    diff_url = combined_diff_url(github, commits) if len(commits) > 1 else None
    if diff_url:
        sections.append(f"[查看汇总 diff]({diff_url})")
    if commits:
        sections.append("**逐提交 diff**")
        sections.extend(
            f"- [{sha[:7]}]({github.web}/commit/{sha}) · <code>{html.escape(subject)}</code>"
            for sha, subject in commits.items()
        )
    details = defaultdict(list)
    for (path, kind), (first, second) in sorted(totals.items()):
        if kind == "text":
            change = line_counts(first, second)
        else:
            change = f"{first:+,} B"
        details[path].append(change)
    if details:
        entries = {}
        for path, operations in statuses.items():
            marks = " ".join(icon for status, (icon, _) in STATUS_MARKS.items() if status in operations)
            entries[path] = " · ".join([marks, *details[path]])
        sections.append(" · ".join(STATUS_LABELS.values()))
        sections.append(file_tree(entries))
    return github.publish_summary(issue, prefix, heading, sections)


def report_close(github, issue, head, closed_at):
    commits = attributed_commits(ZERO_SHA, head, github.repository).get(issue, {})
    fingerprint = hashlib.sha256(" ".join(sorted(commits)).encode("ascii")).hexdigest()
    commit_prefix = f"{CLOSE_MARKER}\n<!-- issue-changes:commits {fingerprint} "
    prefix = f"{commit_prefix}closed-at={closed_at} -->\n"
    previous = github.summaries(issue)
    summary = previous[-1] if previous else None
    previous_body = summary["body"] if summary else ""
    # A retry of the same closure can finish cleanup using the already posted report.
    if not previous_body.startswith(prefix):
        if previous_body.startswith(commit_prefix):
            body = prefix + previous_body.split("\n", 2)[2]
            summary = github.request(f"/issues/{issue}/comments", "POST", {"body": body})
        else:
            summary = publish_new_summary(github, issue, prefix, commits)

    # Keep the old report available until GitHub has accepted the replacement.
    for comment in previous:
        if comment["id"] != summary["id"]:
            try:
                github.request(f"/issues/comments/{comment['id']}", "DELETE")
            except HTTPError as error:
                if error.code != 404:
                    raise
    return summary


def set_summary_pin(github, summary, pinned):
    path = f"/issues/comments/{summary['id']}"
    if "pin" not in summary:
        summary = github.request(path)
    if bool(summary.get("pin")) != pinned:
        github.request(path + "/pin", "PUT" if pinned else "DELETE")


def main():
    if os.environ["GITHUB_EVENT_NAME"] != "issues":
        return
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    github = GitHub()
    issue = event["issue"]["number"]
    current = github.request(f"/issues/{issue}")
    if event["action"] == "closed" and current["state"] == "closed":
        closed_at = event["issue"].get("closed_at")
        if closed_at == current.get("closed_at"):
            summary = report_close(github, issue, os.environ["GITHUB_SHA"], closed_at)
            set_summary_pin(github, summary, pinned=True)
    elif event["action"] == "reopened" and current["state"] == "open":
        for summary in github.summaries(issue):
            set_summary_pin(github, summary, pinned=False)


if __name__ == "__main__":
    main()
