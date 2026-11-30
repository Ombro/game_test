"""Publish Git change reports for GitHub Issues from Actions events."""

import html
import json
import os
import re
import subprocess
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SHA = r"[0-9a-f]{40}"
ZERO_SHA = "0" * 40
PUSH_MARKER = re.compile(rf"<!-- issue-changes:push (\d+) ({SHA}) ({SHA}) (\d+) -->")
CLOSE_MARKER = "<!-- issue-changes:closed -->"
BRANCH_ISSUE = re.compile(r"^issue[-/]([1-9]\d*)(?:[-/]|$)", re.IGNORECASE)
SENSITIVE_PATH = "tools/rclone.conf"
COMMENT_BYTES = 55_000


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


def push_range(event):
    branch = event["ref"][len("refs/heads/"):]
    match = BRANCH_ISSUE.match(branch)
    branch_issue = int(match.group(1)) if match else 0
    before, after = event["before"], event["after"]
    ensure_commit(after)
    if before == ZERO_SHA:
        default_branch = event["repository"]["default_branch"]
        # The event's compare URL can retain the original base of a new branch.
        comparison = re.search(
            r"/compare/([0-9a-f]{7,40})\.{2,3}[0-9a-f]{7,40}$", event.get("compare", "")
        )
        if comparison:
            base = subprocess.run(
                ("git", "rev-parse", "--verify", comparison.group(1) + "^{commit}"),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            if base.returncode == 0:
                before = decode(base.stdout).strip()
        if before == ZERO_SHA and branch != default_branch:
            base = subprocess.run(
                ("git", "merge-base", after, "refs/remotes/origin/" + default_branch),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            if base.returncode == 0:
                before = decode(base.stdout).strip()
    return branch, before, after, branch_issue


@lru_cache(maxsize=None)
def attributed_commits(before, after, branch_issue, repository):
    ensure_commit(after)
    revisions = [after]
    if before != ZERO_SHA:
        ensure_commit(before)
        revisions.append("^" + before)
    fields = decode(git("log", "-z", "--reverse", "--topo-order", "--format=%H%x00%B", *revisions)).split("\0")
    reference = re.compile(
        rf"(?<![\w/#-])(?:{re.escape(repository)})?#([1-9]\d{{0,9}})\b", re.IGNORECASE
    )
    issues = defaultdict(list)
    for sha, message in zip(fields[0::2], fields[1::2]):
        numbers = {int(number) for number in reference.findall(message)}
        if branch_issue:
            numbers.add(branch_issue)
        for number in numbers:
            issues[number].append(sha)
    return issues


@lru_cache(maxsize=None)
def empty_tree():
    return decode(git("hash-object", "-w", "-t", "tree", "--stdin", data=b"")).strip()


@lru_cache(maxsize=None)
def diff_args(sha):
    parents = decode(git("rev-list", "--parents", "-n", "1", sha)).split()[1:]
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
        if filename.lower() == SENSITIVE_PATH:
            changes.append((filename, "hidden", 0, 0))
        elif additions == b"-":
            _, _, old_oid, new_oid, _ = decode(metadata).split()
            changes.append((filename, "binary", blob_size(old_oid), blob_size(new_oid)))
        else:
            changes.append((filename, "text", int(additions), int(deletions)))
    return changes


def code(value):
    # Keep file names and refs on one Markdown line, even if they contain control characters.
    escaped = json.dumps(value, ensure_ascii=False)[1:-1]
    return "<code>" + html.escape(escaped).replace("|", "&#124;") + "</code>"


def diff_preview(sha):
    if not any(kind == "text" for _, kind, _, _ in file_changes(sha)):
        return ""
    patch = git(
        *diff_args(sha), "--patch", "--no-color", "--",
        ".", ":(exclude,top,icase,literal)" + SENSITIVE_PATH,
    )
    preview = decode(patch[:10_000]).rstrip("\n")
    fence = "`" * max(3, max((len(run) + 1 for run in re.findall(r"`+", preview)), default=3))
    clipped = "\n\nDiff 预览已截断，完整 diff 可从上方提交链接查看。" if len(patch) > 10_000 else ""
    return f"\n<details>\n<summary>查看 diff</summary>\n\n{fence}diff\n{preview}\n{fence}\n{clipped}\n</details>"


class GitHub:
    def __init__(self):
        self.repository = os.environ["GITHUB_REPOSITORY"]
        self.api = os.environ["GITHUB_API_URL"] + "/repos/" + self.repository
        self.web = os.environ["GITHUB_SERVER_URL"] + "/" + self.repository
        self.run_id = os.environ["GITHUB_RUN_ID"]
        self.run_url = self.web + "/actions/runs/" + self.run_id
        self.token = os.environ["GH_TOKEN"]

    def request(self, path, method="GET", body=None):
        request = Request(self.api + path, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + self.token,
            "Content-Type": "application/json",
        }, method=method, data=json.dumps(body).encode() if body is not None else None)
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    def comments(self, issue):
        page = 1
        while True:
            batch = self.request(f"/issues/{issue}/comments?per_page=100&page={page}")
            yield from (comment for comment in batch if comment["user"]["login"] == "github-actions[bot]")
            if len(batch) < 100:
                break
            page += 1

    def upsert(self, issue, comments, marker, heading, sections):
        footer = f"\n\n[查看本次 Action 报告]({self.run_url})"
        prefix = marker + "\n" + heading
        body = limited_markdown(prefix, sections, footer, COMMENT_BYTES)
        marker_prefix = (
            CLOSE_MARKER + "\n" if marker == CLOSE_MARKER else f"<!-- issue-changes:push {self.run_id} "
        )

        for comment in comments:
            if comment["body"].startswith(marker_prefix):
                if comment["body"] != body:
                    self.request(f"/issues/comments/{comment['id']}", "PATCH", {"body": body})
                break
        else:
            self.request(f"/issues/{issue}/comments", "POST", {"body": body})

        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            remaining = max(0, 950_000 - output.tell())
            if remaining > 250:
                output.write(limited_markdown(heading, sections, "", remaining) + "\n\n")


def limited_markdown(heading, sections, footer, limit):
    notice = "\n\n其余内容已截断，可从提交或对应的推送评论查看。"
    remaining = limit - len((heading + footer + notice).encode())
    output = [heading]
    for section in sections:
        remaining -= len(section.encode()) + 2
        if remaining < 0:
            output.append(notice)
            break
        output.append("\n\n" + section)
    return "".join(output) + footer


def report_push(github, event):
    branch, before, after, branch_issue = push_range(event)
    attributed = attributed_commits(before, after, branch_issue, github.repository)
    marker = f"<!-- issue-changes:push {github.run_id} {before} {after} {branch_issue} -->"
    for issue, commits in sorted(attributed.items()):
        try:
            details = github.request(f"/issues/{issue}")
        except HTTPError as error:
            if error.code != 404:
                raise
            continue
        if "pull_request" in details:
            continue

        summaries = []
        previews = []
        for sha in commits:
            link = f"[{sha[:7]}]({github.web}/commit/{sha})"
            files = []
            for path, kind, old, new in file_changes(sha):
                if kind == "text":
                    change = f"+{old:,} / −{new:,} 行"
                elif kind == "binary":
                    change = f"{old:,} → {new:,} B（{new - old:+,} B）"
                    if old == new:
                        change += "，大小相同"
                else:
                    change = "配置内容已隐藏"
                files.append(f"- {code(path)} · {change}")
            summaries.append(f"**提交 {link}**\n\n" + "\n".join(files))
            preview = diff_preview(sha)
            if preview:
                previews.append(f"**提交 {link}**\n{preview}")

        heading = f"### 推送变更 · #{issue}\n\n分支 {code(branch)}，关联 {len(commits)} 个提交。"
        sections = summaries + previews
        github.upsert(issue, list(github.comments(issue)), marker, heading, sections)
        if github.request(f"/issues/{issue}")["state"] == "closed":
            report_close(github, issue)


def report_close(github, issue):
    comments = list(github.comments(issue))
    commits = {}
    pushes = []
    unavailable = []
    for comment in comments:
        marker = PUSH_MARKER.fullmatch(comment["body"].split("\n", 1)[0])
        if not marker:
            continue
        _, before, after, branch_issue = marker.groups()
        link = f"[推送 {after[:7]}]({comment['html_url']})"
        try:
            attributed = attributed_commits(before, after, int(branch_issue), github.repository)
        except subprocess.CalledProcessError:
            unavailable.append(link)
            continue
        commits.update(dict.fromkeys(attributed.get(issue, [])))
        pushes.append(link)

    totals = defaultdict(lambda: [0, 0, 0])
    for sha in commits:
        for path, kind, old, new in file_changes(sha):
            total = totals[path, kind]
            total[0] += old if kind == "text" else new - old
            total[1] += new if kind == "text" else 0
            total[2] += 1

    heading = (
        f"### 关闭汇总 · #{issue}\n\n"
        f"{len(pushes) + len(unavailable)} 次推送，{len(commits)} 个去重提交，{len({path for path, _ in totals})} 个文件。"
    )
    sections = []
    if unavailable:
        sections.append("部分历史提交无法读取，仍可查看原评论。" + "、".join(unavailable))
    if not pushes:
        sections.append("当前没有可汇总的推送记录。")
    for (path, kind), (first, second, count) in sorted(totals.items()):
        if kind == "text":
            change = f"文本累计 +{first:,} / −{second:,} 行"
        elif kind == "binary":
            change = f"非文本累计 {first:+,} B"
        else:
            change = "配置内容已隐藏"
        sections.append(f"- {code(path)} · {change} · {count} 次变更")
    if pushes:
        sections.append("**推送记录**")
        sections.extend(f"- {link}" for link in pushes)
    github.upsert(issue, comments, CLOSE_MARKER, heading, sections)


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    github = GitHub()
    if os.environ["GITHUB_EVENT_NAME"] == "push":
        if not event["deleted"]:
            report_push(github, event)
    elif event["action"] == "closed":
        issue = event["issue"]["number"]
        if github.request(f"/issues/{issue}")["state"] == "closed":
            report_close(github, issue)


if __name__ == "__main__":
    main()
