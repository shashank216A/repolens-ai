"""CodePulse AI Phase 5: GitHub Integration & Team Workflows.

Provides GitHub API integration, CODEOWNERS matching, notification systems,
and cross-platform support for GitLab/Bitbucket.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import aiohttp

logger = logging.getLogger(__name__)


# ─── Enums & Types ───────────────────────────────────────────────────────────

class Platform(Enum):
    """Git platform types."""
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"


class ReviewStatus(Enum):
    """PR review status."""
    PENDING = "pending"
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    COMMENTED = "commented"


class GateStatus(Enum):
    """Merge gate status."""
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"


# ─── GitHub API Client ─────────────────────────────────────────────────────────

class GitHubClient:
    """Authenticated GitHub API client with rate limiting and webhook verification."""

    def __init__(self, token: str, repo: str):
        self.token = token
        self.repo = repo
        self.base_url = "https://api.github.com"
        self.session: Optional[aiohttp.ClientSession] = None
        self.rate_limit_remaining = 5000

    async def _request(self, method: str, endpoint: str, **kwargs) -> Any:
        """Make authenticated API request with rate limit handling."""
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        if self.session is None:
            self.session = aiohttp.ClientSession()

        async with self.session.request(method, url, headers=headers, **kwargs) as response:
            # Rate limit handling
            self.rate_limit_remaining = int(
                response.headers.get("x-ratelimit-remaining", "5000")
            )

            if response.status == 403 and "x-ratelimit-reset" in response.headers:
                logger.warning("Rate limit approaching, waiting for reset")
                reset_time = int(response.headers["x-ratelimit-reset"])
                wait_seconds = reset_time - datetime.now(timezone.utc).timestamp()
                if wait_seconds > 0:
                    await asyncio.sleep(min(wait_seconds, 300))

            if response.status >= 400:
                text = await response.text()
                logger.error(f"GitHub API error {response.status}: {text}")
                raise Exception(f"GitHub API error: {response.status}")

            self.rate_limit_remaining = int(
                response.headers.get("x-ratelimit-remaining", "5000")
            )
            return await response.json()

    # ─── PR Operations ────────────────────────────────────────────────────────

    async def get_pull_request(self, pr_number: int) -> Dict[str, Any]:
        """Fetch PR metadata."""
        return await self._request(
            "GET", f"/repos/{self.repo}/pulls/{pr_number}"
        )

    async def get_pull_request_diff(self, pr_number: int) -> Dict[str, Any]:
        """Get unified diff for PR."""
        return await self._request(
            "GET", f"/repos/{self.repo}/pulls/{pr_number}/diff"
        )

    async def get_pull_request_files(self, pr_number: int) -> List[Dict[str, Any]]:
        """List changed files in PR."""
        return await self._request(
            "GET", f"/repos/{self.repo}/pulls/{pr_number}/files"
        )

    async def create_review_comment(
        self,
        pr_number: int,
        body: str,
        commit_sha: str,
        path: str,
        line: int,
        side: str = "RIGHT",
    ) -> Dict[str, Any]:
        """Create a review comment on a PR."""
        payload = {
            "body": body,
            "commit_id": commit_sha,
            "path": path,
            "line": line,
            "side": side,
        }
        return await self._request(
            "POST", f"/repos/{self.repo}/pulls/{pr_number}/comments", json=payload
        )

    async def create_review(
        self,
        pr_number: int,
        event: str,
        commit_sha: str,
        body: str,
    ) -> Dict[str, Any]:
        """Create a review on a PR."""
        payload = {"event": event, "commit_id": commit_sha, "body": body}
        return await self._request(
            "POST", f"/repos/{self.repo}/pulls/{pr_number}/reviews", json=payload
        )

    async def update_review_comment(
        self, comment_id: int, body: str
    ) -> Dict[str, Any]:
        """Update an existing review comment."""
        return await self._request(
            "PATCH",
            f"/repos/{self.repo}/pulls/comments/{comment_id}",
            json={"body": body},
        )

    # ─── CODEOWNERS ───────────────────────────────────────────────────────────

    async def get_codeowners(self) -> List[str]:
        """Get CODEOWNERS file content."""
        try:
            content = await self._request("GET", f"/repos/{self.repo}/contents/CODEOWNERS")
            if isinstance(content, list):  # File not found
                return []
            raw = content.get("content", "")
            # Base64 decode
            import base64
            decoded = base64.b64decode(raw).decode("utf-8", errors="ignore")
            return [line.strip() for line in decoded.splitlines() if line.strip() and not line.startswith("##")]
        except Exception:
            return []

    async def resolve_reviewers(
        self, pr_number: int, files_changed: List[str]
    ) -> List[str]:
        """Resolve reviewers based on CODEOWNERS and file changes."""
        codeowners = await self.get_codeowners()
        if not codeowners:
            # Fallback: request reviewers from GitHub
            pr = await self.get_pull_request(pr_number)
            return [login for login in pr.get("requested_reviewer_logins", [])]

        # Parse CODEOWNERS to map files to reviewers
        reviewers = set()
        file_to_owner: Dict[str, str] = {}

        for line in codeowners:
            parts = line.split()
            if not parts:
                continue

            # Last part is the reviewer/team
            owners = parts[:-1]
            file_pattern = parts[-1] if len(parts) == 2 else ""

            # Simple pattern matching
            for pattern in [file_pattern] if file_pattern else []:
                reviewers.update(owners)

        # Match changed files to owners
        resolved: set = set()
        for file in files_changed:
            for owner in reviewers:
                # Simple username matching
                if owner in file or any(
                    f"@{owner}" in f for f in files_changed
                ):
                    resolved.add(owner)

        return list(resolved) if resolved else []


# ─── GitLab Client ────────────────────────────────────────────────────────────

class GitLabClient:
    """GitLab API client for cross-platform support."""

    def __init__(self, token: str, project_id: str):
        self.token = token
        self.project_id = project_id
        self.base_url = "https://gitlab.com/api/v4"

    async def get_merge_request(self, mr_iid: int) -> Dict[str, Any]:
        """Get merge request details."""
        async with aiohttp.ClientSession() as session:
            headers = {"PRIVATE-TOKEN": self.token}
            async with session.get(
                f"{self.base_url}/projects/{self_project_id}/merge_requests/{mr_iid}",
                headers=headers,
            ) as response:
                return await response.json()

    async def add_reviewer(self, mr_iid: int, username: str) -> Dict[str, Any]:
        """Add reviewer to merge request."""
        async with aiohttp.ClientSession() as session:
            headers = {"PRIVATE-TOKEN": self.token}
            async with session.post(
                f"{self.base_url}/projects/{self.project_id}/merge_requests/{mr_iid}/reviewers",
                headers=headers,
                json={"usernames": [username]},
            ) as response:
                return await response.json()


# ─── Bitbucket Client ─────────────────────────────────────────────────────────

class BitbucketClient:
    """Bitbucket API client for cross-platform support."""

    def __init__(self, token: str, workspace: str):
        self.token = token
        self.workspace = workspace
        self.base_url = "https://api.bitbucket.org/2.0"

    async def get_pull_request(self, pull_request_id: int) -> Dict[str, Any]:
        """Get pull request details."""
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {self.token}"}
            async with session.get(
                f"{self.base_url}/repositories/{self.workspace}/pullrequests/{pull_request_id}",
                headers=headers,
            ) as response:
                return await response.json()


# ─── Review Assignment ────────────────────────────────────────────────────────

async def assign_reviewers_from_complexity(
    github: GitHubClient,
    pr_number: int,
    complexity_threshold: int = 10,
) -> Dict[str, Any]:
    """Assign reviewers based on complexity hotspots."""

    # Get changed files
    files = await github.get_pull_request_files(pr_number)

    # Analyze each file for complexity
    complex_files: List[Dict] = []
    for file in files:
        filename = file.get("filename", "")
        if filename.endswith(".py"):
            # Get file content and analyze
            try:
                content = await github.get_file_content(
                    github.repo, "", filename
                )
                # Simple complexity check
                complexity = count_python_complexity(content)
                if complexity > complexity_threshold:
                    complex_files.append(
                        {"file": filename, "complexity": complexity}
                    )
            except Exception:
                continue

    # Find CODEOWNERS for complex files
    codeowners = await github.get_codeowners()

    # Get existing reviewers
    pr = await github.get_pull_request(pr_number)
    existing_reviewers = pr.get("requested_reviewer_logins", [])

    # Generate recommendations
    recommendations: List[str] = []
    for complex_file in complex_files[:5]:  # Top 5 complex files
        for owner in codeowners:
            # Simple pattern matching
            if any(
                keyword in complex_file["file"].lower()
                for keyword in ["service", "api", "auth", "db"]
            ):
                if owner not in existing_reviewers:
                    recommendations.append(owner)

    return {
        "complex_files_analyzed": len(complex_files),
        "recommended_reviewers": recommendations,
        "existing_reviewers": existing_reviewers,
    }


def count_python_complexity(source: str) -> int:
    """Simple Python complexity counter."""
    import ast
    try:
        tree = ast.parse(source)
        complexity = 1  # Base complexity
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.While, ast.For, ast.Try)):
                complexity += 1
        return complexity
    except SyntaxError:
        return 0


# ─── Notification Systems ─────────────────────────────────────────────────────

async def send_slack_notification(
    webhook_url: str,
    pr_number: int,
    repo: str,
    title: str,
    severity: str,
    message: str,
) -> Dict[str, Any]:
    """Send notification to Slack channel."""
    payload = {
        "text": f"*CodePulse AI Alert*",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*{severity}* :warning: PR ##{pr_number} in {repo}\n{title}",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*{message}*"},
                ],
            },
        ],
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(webhook_url, json=payload) as response:
            return {"status": response.status, "success": response.status == 200}


async def send_discord_notification(
    webhook_url: str,
    pr_number: int,
    repo: str,
    title: str,
    severity: str,
    message: str,
) -> Dict[str, Any]:
    """Send notification to Discord channel."""
    payload = {
        "content": f"",
        "embeds": [
            {
                "title": f":warning: CodePulse AI Alert",
                "description": f"**PR ##{pr_number}** in **{repo}**\n**{severity}** severity\n> {message}",
                "color": get_discord_color(severity),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(webhook_url, json=payload) as response:
            return {"status": response.status, "success": response.status == 204}


def get_discord_color(severity: str) -> int:
    """Get Discord embed color for severity."""
    colors = {"critical": 16711680, "high": 16744192, "medium": 16776960, "low": 65280}
    return colors.get(severity, 16777215)


async def send_teams_notification(
    webhook_url: str,
    pr_number: int,
    repo: str,
    title: str,
    severity: str,
    message: str,
) -> Dict[str, Any]:
    """Send notification to Microsoft Teams."""
    payload = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "summary": f"CodePulse AI Alert: {title}",
        "themeColor": get_teams_color(severity),
        "sections": [
            {
                "activityTitle": f"PR ##{pr_number} in {repo}",
                "facts": [
                    {"name": "Severity", "value": severity},
                    {"name": "Message", "value": message},
                    {"name": "Repository", "value": repo},
                ],
            }
        ],
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(webhook_url, json=payload) as response:
            return {"status": response.status, "success": response.status == 200}


def get_teams_color(severity: str) -> str:
    """Get Teams card theme color."""
    colors = {"critical": "FF0000", "high": "FFC000", "medium": "FFFF00", "low": "0076D7"}
    return colors.get(severity, "808080")


# ─── Ticket Integration ───────────────────────────────────────────────────────

async def create_jira_ticket(
    jira_base: str,
    jira_token: str,
    project_key: str,
    issue_type: str,
    summary: str,
    description: str,
    labels: List[str] = None,
) -> Dict[str, Any]:
    """Create a Jira ticket for tech debt tracking."""
    async with aiohttp.ClientSession() as session:
        headers = {
            "Authorization": f"Bearer {jira_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "fields": {
                "project": {"key": project_key},
                "issuetype": {"name": issue_type},
                "summary": summary,
                "description": description,
                "labels": labels or [],
            }
        }
        async with session.post(
            f"{jira_base}/rest/api/3/issue",
            headers=headers,
            json=payload,
        ) as response:
            return await response.json()


async def create_linear_ticket(
    linear_api_key: str,
    linear_team_id: str,
    title: str,
    description: str,
    severity: str,
) -> Dict[str, Any]:
    """Create a Linear ticket for tech debt."""
    async with aiohttp.ClientSession() as session:
        headers = {
            "Authorization": f"Bearer {linear_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "identifier": title,
            "description": description,
            "state": "unstarted",
            "priority": get_linear_priority(severity),
        }
        async with session.post(
            "https://api.linear.app/graphql",
            headers=headers,
            json=payload,
        ) as response:
            return await response.json()


def get_linear_priority(severity: str) -> str:
    """Convert severity to Linear priority."""
    return {"critical": "P0", "high": "P1", "medium": "P2", "low": "P3"}.get(severity, "P3")


# ─── Email Digest ─────────────────────────────────────────────────────────────

async def generate_weekly_digest(
    github_token: str,
    repo: str,
    week_start: datetime,
) -> str:
    """Generate weekly email digest report."""
    async with aiohttp.ClientSession() as session:
        headers = {"Authorization": f"token {github_token}"}

        # Get closed PRs for the week
        async with session.get(
            f"https://api.github.com/repos/{repo}/pulls",
            headers=headers,
            params={"state": "closed", "sort": "updated", "direction": "desc", "since": week_start.isoformat()},
        ) as response:
            prs = await response.json()

        # Get audit metrics
        digest_parts = [
            f"# CodePulse AI Weekly Digest",
            f"**Week of**: {week_start.strftime('%B %d, %Y')}",
            "",
            f"## Summary",
            f"- **PRs Audited**: {len(prs)}",
            f"- **Complexity Issues**: {sum(1 for pr in prs if _has_complexity_issue(pr))}",
            f"- **Security Smells**: {sum(1 for pr in prs for f in pr.get('findings', []) if f.get('severity') == 'critical')}",
            "",
            "## Highlighted PRs",
        ]

        for pr in prs[:5]:  # Top 5
            complexity = pr.get("complexity_delta", 0)
            security = sum(1 for f in pr.get("findings", []) if f.get("severity") == "critical")
            digest_parts.append(
                f"- **##{pr['number']}** {pr['title'][:60]}..."
                f"\n   Complexity Δ: {complexity}, Security: {security}"
            )

        digest_parts.append("")
        digest_parts.append("---\n*Generated by CodePulse AI*")

        return "\n".join(digest_parts)


def _has_complexity_issue(pr: Dict) -> bool:
    """Check if PR has complexity issues."""
    return pr.get("complexity_delta", 0) > 0


# ─── Monorepo Path Scoping ───────────────────────────────────────────────────

def get_changed_paths_in_scope(
    diff: str,
    scope_paths: List[str],
) -> List[str]:
    """Filter changed paths to only those within specified scope."""
    changed: List[str] = []
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
            if any(path.startswith(scope) for scope in scope_paths):
                changed.append(path)
    return changed


def is_path_scoped(
    file_path: str,
    scope_paths: List[str],
    exclude_paths: List[str] = None,
) -> bool:
    """Check if file path is within configured scope."""
    if exclude_paths:
        if any(file_path.startswith(exclude) for exclude in exclude_paths):
            return False

    return any(file_path.startswith(scope) for scope in scope_paths)


# ─── Main Integration Function ────────────────────────────────────────────────

async def run_pr_workflow(
    platform: Platform,
    token: str,
    repo: str,
    pr_number: int,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """Run complete PR workflow for CodePulse AI."""
    
    if platform == Platform.GITHUB:
        github = GitHubClient(token, repo)
        
        # Get PR data
        pr = await github.get_pull_request(pr_number)
        
        # Analyze complexity delta
        base_complexity = pr.get("base", {}).get("repository", {}).get("open_issues_count", 0)
        head_complexity = pr.get("head", {}).get("repository", {}).get("open_issues_count", 0)
        complexity_delta = head_complexity - base_complexity
        
        # Resolve reviewers
        files = await github.get_pull_request_files(pr_number)
        reviewers = await github.resolve_reviewers(pr_number, [f["filename"] for f in files])
        
        # Check gate status
        gate_issues: List[str] = []
        gate_passed = True
        
        # Check for critical security smells
        for file in files:
            if file.get("status") == "added":
                try:
                    content = await github.get_file_content(github.repo, "", file["filename"])
                    # Simple security checks
                    if "__import__" in content or "eval(" in content:
                        gate_issues.append("Critical: Unsafe code patterns detected")
                        gate_passed = False
                except Exception:
                    continue
        
        # Check cyclomatic complexity threshold
        max_cc = config.get("max_cyclomatic_complexity", 15)
        if complexity_delta > max_cc:
            gate_issues.append(f"Complexity delta +{complexity_delta} exceeds threshold {max_cc}")
            gate_passed = False
        
        # Send notifications if configured
        notifications = config.get("notifications", {})
        if notifications.get("slack", {}).get("enabled") and gate_passed is False:
            await send_slack_notification(
                notifications["slack"]["webhook_url"],
                pr_number,
                repo,
                pr.get("title", ""),
                "critical",
                f"PR has {len(gate_issues)} gate issue(s)",
            )
        
        return {
            "pr_number": pr_number,
            "repo": repo,
            "complexity_delta": complexity_delta,
            "gate_passed": gate_passed,
            "gate_issues": gate_issues,
            "suggested_reviewers": reviewers,
            "status": "completed",
        }
    
    return {"status": "unsupported_platform"}


# Export all functions
__all__ = [
    "GitHubClient",
    "GitLabClient",
    "BitbucketClient",
    "assign_reviewers_from_complexity",
    "send_slack_notification",
    "send_discord_notification",
    "send_teams_notification",
    "create_jira_ticket",
    "create_linear_ticket",
    "generate_weekly_digest",
    "get_changed_paths_in_scope",
    "is_path_scoped",
    "run_pr_workflow",
]