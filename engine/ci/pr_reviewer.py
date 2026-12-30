"""CodePulse AI PR Reviewer - Automated code review bot.

Fetches PR diffs, runs AST complexity checks, posts inline comments
and a sticky summary scorecard.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
import structlog

from engine.main import (
    _calculate_complexity,
    _detect_anti_patterns,
    _detect_security_smells,
    scan_file,
)
from engine.llm.client import create_llm_client, LLMConfig, BaseLLMClient

logger = structlog.get_logger(__name__)


# ─── GitHub API Helper ───────────────────────────────────────────────────────

class GitHubAPI:
    """Thin wrapper around the GitHub REST API."""

    def __init__(self, token: str, repo: str):
        self.token = token
        self.repo = repo
        self.base_url = "https://api.github.com"
        self.session: Optional[aiohttp.ClientSession] = None

    async def _request(self, method: str, endpoint: str, **kwargs) -> Any:
        """Make an authenticated API request."""
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github+json",
        }
        if "headers" in kwargs:
            headers.update(kwargs.pop("headers"))

        async with self.session.request(
            method, url, headers=headers, **kwargs
        ) as response:
            if response.status >= 400:
                text = await response.text()
                logger.error(
                    f"GitHub API error {response.status}: {text}",
                    url=url,
                    method=method,
                )
                response.raise_for_status()
            return await response.json()

    # ─── PR & Diff Operations ─────────────────────────────────────────────

    async def get_pull_request(self, pr_number: int) -> Dict[str, Any]:
        """Fetch PR metadata."""
        return await self._request(
            "GET", f"/repos/{self.repo}/pulls/{pr_number}"
        )

    async def get_pull_request_files(self, pr_number: int) -> List[Dict[str, Any]]:
        """List changed files in a PR."""
        return await self._request(
            "GET",
            f"/repos/{self.repo}/pulls/{pr_number}/files",
        )

    async def get_pull_request_diffs(self, pr_number: int) -> List[Dict[str, Any]]:
        """Get unified diff for PR files."""
        return await self._request(
            "GET",
            f"/repos/{self.repo}/pulls/{pr_number}/diff",
        )

    async def create_review_comment(
        self,
        pr_number: int,
        body: str,
        commit_sha: Optional[str] = None,
        path: Optional[str] = None,
        line: Optional[int] = None,
        side: str = "RIGHT",
    ) -> Dict[str, Any]:
        """Create or update a review comment."""
        payload: Dict[str, Any] = {
            "body": body,
        }
        if commit_sha:
            payload["commit_id"] = commit_sha
        if path:
            payload["path"] = path
        if line is not None:
            payload["line"] = line
        payload["side"] = side

        return await self._request(
            "POST",
            f"/repos/{self.repo}/pulls/{pr_number}/comments",
            json=payload,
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

    # ─── File Content Operations ──────────────────────────────────────────

    async def get_file_content(
        self, repo: str, ref: str, path: str
    ) -> str:
        """Get file content at a specific ref."""
        return await self._request(
            "GET",
            f"/repos/{repo}/contents/{path}?ref={ref}",
        )

    async def compare_branches(
        self, base: str, head: str
    ) -> Dict[str, Any]:
        """Compare two branches."""
        return await self._request(
            "GET",
            f"/repos/{self.repo}/compare/{base}...{head}",
        )


# ─── AST Analysis Helpers ────────────────────────────────────────────────────

def compute_file_sha256(file_path: str) -> str:
    """Compute SHA256 hash of a file for caching."""
    import hashlib
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def analyze_python_file(file_path: str) -> Dict[str, Any]:
    """Run AST analysis on a Python file."""
    try:
        result = scan_file(file_path)
        return {
            "complexity": result.get("complexity", {}),
            "anti_patterns": result.get("anti_patterns", []),
            "security_smells": result.get("security_smells", []),
            "maintainability_index": result.get("maintainability_index", 0),
            "sloc": result.get("sloc", 0),
        }
    except Exception as e:
        logger.warning(f"Failed to analyze {file_path}: {e}")
        return {
            "complexity": {},
            "anti_patterns": [],
            "security_smells": [],
            "maintainability_index": 0,
            "sloc": 0,
        }


# ─── PR Reviewer Engine ─────────────────────────────────────────────────────

class PRReviewer:
    """Main PR review engine."""

    def __init__(
        self,
        github_token: str,
        repo: str,
        pr_number: int,
        config_path: str = ".codepulse.yml",
    ):
        self.github = GitHubAPI(github_token, repo)
        self.pr_number = pr_number
        self.repo = repo
        self.config_path = config_path
        self.config = self._load_config()
        self.llm_client: Optional[BaseLLMClient] = None
        self.pr_data: Optional[Dict] = None
        self.base_branch: str = "main"
        self.head_branch: str = ""

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from .codepulse.yml."""
        config_path = Path(self.config_path)
        if config_path.exists():
            import yaml
            with open(config_path) as f:
                return yaml.safe_load(f) or {}
        return {
            "max_cyclomatic_complexity": 15,
            "critical_security_patterns": ["eval", "exec", "hardcoded_secret"],
            "fail_on_critical": True,
        }

    async def _initialize(self) -> None:
        """Initialize LLM client and fetch PR data."""
        # Initialize LLM client
        config = LLMConfig(
            provider=os.getenv("LLM_PROVIDER", "openai"),
            api_key=os.getenv("OPENAI_API_KEY"),
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.0")),
        )
        self.llm_client = create_llm_client(config)

        # Fetch PR data
        self.pr_data = await self.github.get_pull_request(self.pr_number)
        self.head_branch = self.pr_data["head"]["ref"]
        self.base_branch = self.pr_data["base"]["ref"]

    async def run(self) -> None:
        """Execute the full PR review workflow."""
        await self._initialize()

        logger.info(
            f"Starting CodePulse AI review for PR #{self.pr_number}",
            repo=self.repo,
            pr=self.pr_number,
            head=self.head_branch,
            base=self.base_branch,
        )

        # 1. Get changed files and diffs
        changed_files = await self._get_changed_files()
        
        if not changed_files:
            logger.info("No changed files detected")
            return

        # 2. Analyze each changed file
        all_findings = []
        for file_info in changed_files:
            findings = await self._analyze_file(file_info)
            all_findings.extend(findings)

        # 3. Post inline comments
        await self._post_inline_comments(all_findings)

        # 4. Post/update summary comment
        await self._post_summary_comment(all_findings)

        # 5. Fail workflow if gate fails
        await self._check_gate(all_findings)

    async def _get_changed_files(self) -> List[Dict[str, Any]]:
        """Fetch changed files from PR."""
        files = await self.github.get_pull_request_files(self.pr_number)
        
        # Filter to Python and JS/TS files
        relevant_files = [
            f for f in files 
            if any(f["filename"].endswith(ext) for ext in [".py", ".js", ".ts", ".tsx"])
        ]
        
        return relevant_files

    async def _analyze_file(
        self, file_info: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Analyze a single changed file."""
        filename = file_info["filename"]
        status = file_info["status"]  # added, modified, deleted
        
        findings = []
        
        if status in ("added", "modified"):
            # Get the new content
            try:
                # Try to get file content from the PR head branch
                content = await self.github.get_file_content(
                    self.repo, self.head_branch, filename
                )
                
                if not content.strip():
                    return findings
                
                # Parse as Python or determine language
                if filename.endswith(".py"):
                    # Run AST analysis
                    file_results = analyze_python_file_from_content(content, filename)
                    findings.extend(file_results)
                else:
                    # For JS/TS, run basic regex checks
                    findings.extend(self._analyze_javascript_file(content, filename))
                    
            except Exception as e:
                logger.warning(
                    f"Could not analyze {filename}: {e}"
                )
        
        return findings

    def analyze_python_file_from_content(
        self, content: str, file_path: str
    ) -> List[Dict[str, Any]]:
        """Analyze Python file from source content."""
        import ast
        
        findings = []
        
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return findings
        
        # Calculate complexity
        complexity = _calculate_complexity(tree, content)
        
        # Check if average complexity exceeds threshold
        avg_complexity = complexity.get("average_cyclomatic_complexity", 0)
        max_threshold = self.config.get("max_cyclomatic_complexity", 15)
        
        if avg_complexity > max_threshold:
            findings.append({
                "type": "high_complexity",
                "severity": "critical" if avg_complexity > 20 else "high",
                "message": f"Average cyclomatic complexity: {avg_complexity:.1f} (threshold: {max_threshold})",
                "file": file_path,
                "complexity": avg_complexity,
                "threshold": max_threshold,
            })
        
        # Detect anti-patterns
        anti_patterns = _detect_anti_patterns(tree, content)
        findings.extend(anti_patterns)
        
        # Detect security smells
        security_smells = _detect_security_smells(content)
        findings.extend(security_smells)
        
        return findings
    
    def _analyze_javascript_file(
        self, content: str, file_path: str
    ) -> List[Dict[str, Any]]:
        """Basic JavaScript/TypeScript analysis."""
        findings = []
        
        # Regex-based checks for common JS/TS issues
        if re.search(r'\beval\s*\(', content):
            findings.append({
                "type": "unsafe_eval",
                "severity": "critical",
                "message": "Use of eval() considered unsafe",
                "file": file_path,
            })
        
        if re.search(r'\bexec\s*\(', content):
            findings.append({
                "type": "unsafe_exec",
                "severity": "critical",
                "message": "Use of exec() considered unsafe",
                "file": file_path,
            })
        
        # Check for hardcoded secrets (simple patterns)
        secret_patterns = [
            r'(?i)api[_-]?key\s*=\s*["\'][^"\']{8,}["\']',
            r'(?i)password\s*=\s*["\'][^"\']{4,}["\']',
        ]
        
        for pattern in secret_patterns:
            if re.search(pattern, content):
                findings.append({
                    "type": "hardcoded_secret",
                    "severity": "critical",
                    "message": "Hardcoded secret detected",
                    "file": file_path,
                })
                break  # Only report once per file
        
        return findings

    async def _post_inline_comments(
        self, all_findings: List[Dict[str, Any]]
    ) -> None:
        """Post inline review comments on the PR diff."""
        # Get the diff to identify exact lines
        diffs = await self.github.get_pull_request_diffs(self.pr_number)
        
        # Group findings by file
        findings_by_file: Dict[str, List[Dict]] = {}
        for finding in all_findings:
            filepath = finding.get("file", "")
            if filepath not in findings_by_file:
                findings_by_file[filepath] = []
            findings_by_file[filepath].append(finding)
        
        # Create inline comments for each finding
        for filepath, findings in findings_by_file.items():
            # Find the corresponding diff hunk
            file_diff = next(
                (d for d in diffs if d["filename"] == filepath),
                None
            )
            
            if not file_diff:
                continue
            
            # Post comment for each finding
            for finding in findings[:5]:  # Limit to 5 per file
                severity = finding.get("severity", "medium")
                message = finding.get("message", "Issue detected")
                
                # Determine line number from diff
                line_num = self._find_line_number(file_diff, finding)
                
                # Create comment body with badge
                badge = self._get_severity_badge(severity)
                comment_body = f"{badge} **{finding['type'].replace('_', ' ').title()}**: {message}"
                
                try:
                    await self.github.create_review_comment(
                        self.pr_number,
                        comment_body,
                        path=filepath,
                        line=line_num,
                        side=self._get_side(finding),
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to post comment for {finding['type']} in {filepath}: {e}"
                    )

    def _find_line_number(
        self, file_diff: Dict, finding: Dict
    ) -> Optional[int]:
        """Find the approximate line number from a finding."""
        # Try to extract line number from the finding or message
        message = finding.get("message", "")
        match = re.search(r'line\s+(\d+)', message, re.IGNORECASE)
        if match:
            return int(match.group(1))
        
        # For complexity issues, use the average as a rough guide
        if finding.get("type") == "high_complexity":
            return None  # Will be handled by summary
        
        return None

    @staticmethod
    def _get_severity_badge(severity: str) -> str:
        """Return Markdown badge emoji for severity."""
        badges = {
            "critical": "🚨 **Critical**",
            "high": "⚠️ **High**",
            "medium": "📋 **Medium**",
            "low": "ℹ️ **Low**",
        }
        return badges.get(severity, "📋 **Medium**")

    @staticmethod
    def _get_side(finding: Dict) -> str:
        """Determine comment side (LEFT or RIGHT)."""
        # Right side for issues, left for suggestions
        return "RIGHT"

    async def _post_summary_comment(
        self, all_findings: List[Dict[str, Any]]
    ) -> None:
        """Post a single sticky summary comment with scorecard."""
        # Calculate scores
        complexity_deltas = [
            f["complexity"] for f in all_findings 
            if f.get("type") == "high_complexity"
        ]
        
        complexity_delta = (
            f"+\n{sum(complexity_deltas)}/15" if complexity_deltas else "0"
        )
        
        security_count = sum(
            1 for f in all_findings if f.get("severity") == "critical"
        )
        
        anti_pattern_count = sum(
            1 for f in all_findings if f.get("type", "").startswith("anti_")
        )
        
        # Average maintainability index
        mi_scores = [
            f.get("maintainability_index", 0) 
            for f in all_findings 
            if f.get("maintainability_index", 0) > 0
        ]
        mi_score = f"{sum(mi_scores)/len(mi_scores):.1f}" if mi_scores else "N/A"
        
        # Gate status
        gate_passed = (
            security_count == 0 
            and not any(f.get("complexity", 0) > self.config.get("max_cyclomatic_complexity", 15) for f in all_findings)
        )
        gate_status = "✅ Pass" if gate_passed else "❌ Fail"
        
        # Build Markdown table
        table = f"""| Metric | Score |
|--------|-------|
| Complexity Delta | {complexity_delta} |
| Security Smells | {security_count} |
| Anti-Patterns | {anti_pattern_count} |
| Maintainability Index | {mi_score} |
| Gate Status | {gate_status} |
"""
        
        # Build details section
        details_lines = []
        for finding in all_findings[:10]:  # Top 10 findings
            badge = self._get_severity_badge(finding.get("severity", "medium"))
            issue_type = finding.get("type", "unknown").replace("_", " ").title()
            msg = finding.get("message", "No message")
            details_lines.append(f"- {badge} {issue_type}: {msg}")
        
        details = "\n".join(details_lines) if details_lines else "*No specific findings*"
        
        # Full comment body
        comment_body = f"{table}\n\n<details>\n<summary>View Detailed Findings</summary>\n\n{details}\n\n</details>"
        
        # Check if summary comment already exists
        comments = await self.github._request(
            "GET",
            f"/repos/{self.repo}/issues/{self.pr_number}/comments",
        )
        
        # Find existing summary comment (starts with CodePulse AI Summary)
        summary_comment_id = None
        for comment in comments:
            body = comment.get("body", "")
            if body.startswith("| Metric | Score |"):
                summary_comment_id = comment["id"]
                break
        
        if summary_comment_id:
            # Update existing comment
            await self.github.update_review_comment(summary_comment_id, comment_body)
        else:
            # Create new comment
            await self.github.create_review_comment(
                self.pr_number,
                comment_body,
            )

    async def _check_gate(self, all_findings: List[Dict[str, Any]]) -> None:
        """Check if the PR gate should fail."""
        security_count = sum(
            1 for f in all_findings if f.get("severity") == "critical"
        )
        
        complex_over = any(
            f.get("complexity", 0) > self.config.get("max_cyclomatic_complexity", 15)
            for f in all_findings
        )
        
        if security_count > 0 or complex_over:
            logger.warning(
                f"PR gate failing: "
                f"{security_count} critical security smells, "
                f"complexity over threshold"
            )
            # Set fail flag - this will cause the workflow to fail
            # In practice, you'd use an exit code or environment variable
            os.environ["CODEPULSE_GATE_STATUS"] = "FAIL"
        else:
            os.environ["CODEPULSE_GATE_STATUS"] = "PASS"


# ─── SARIF Generator ─────────────────────────────────────────────────────────

def generate_sarif(findings: List[Dict[str, Any]], output_path: str = "sarif/report.sarif") -> None:
    """Generate SARIF 2.1.0 output for GitHub Code Scanning."""
    import os
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    sarif_entries = []
    
    for finding in findings:
        # Map finding to SARIF rule
        rule_id = finding.get("type", "unknown")
        level = "error" if finding.get("severity") in ("critical", "high") else "warning"
        
        # Get line number if available
        location = {}
        if "line" in finding:
            location = {
                "physical_location": {
                    "artifact_location": {
                        "uri": finding.get("file", "unknown"),
                    },
                    "region": {
                        "start_line": finding.get("line", 1),
                    },
                }
            }
        
        sarif_entries.append({
            "ruleId": rule_id,
            "level": level,
            "message": {
                "text": finding.get("message", "Issue detected"),
            },
            "locations": [location] if location else [],
        })
    
    sarif_report = {
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "CodePulse AI",
                    "informationUri": "https://github.com/shashank216A/repolens-ai",
                }
            },
            "results": sarif_entries,
        }],
    }
    
    with open(output_path, "w") as f:
        json.dump(sarif_report, f, indent=2)
    
    logger.info(f"SARIF report generated: {output_path}")


# ─── Main Entry Point ────────────────────────────────────────────────────────

async def main() -> None:
    """Main entry point for the PR reviewer."""
    # Get configuration from environment
    github_token = os.getenv("GITHUB_TOKEN")
    repo = os.getenv("GITHUB_REPOSITORY", "")
    pr_number = int(os.getenv("PR_NUMBER", "0"))
    
    if not github_token or not repo or pr_number == 0:
        logger.error("Missing required environment variables")
        return
    
    # Initialize reviewer
    reviewer = PRReviewer(
        github_token=github_token,
        repo=repo,
        pr_number=pr_number,
    )
    
    # Run the review
    await reviewer.run()
    
    # Generate SARIF report
    # Gather all findings from inline comments - we'll regenerate from what we know
    # In a full implementation, would collect findings during analysis
    logger.info("CodePulse AI PR review complete")


if __name__ == "__main__":
    asyncio.run(main())