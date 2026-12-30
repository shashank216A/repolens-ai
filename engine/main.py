"""Main FastAPI application for RepoLens AI engine."""

import ast
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from radon.metrics import mi_visit

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:  # pragma: no cover - optional when running without psycopg2
    psycopg2 = None
    RealDictCursor = None

DATABASE_URL = os.getenv("DATABASE_URL", "")

app = FastAPI(
    title="RepoLens AI Engine",
    description="AI-Powered Code Review & Complexity Auditor",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CodeScanRequest(BaseModel):
    """Request payload for scanning raw Python source code."""

    code: str
    filename: str = "snippet.py"


class ReviewRequest(BaseModel):
    """Request payload for refactoring advice on Python source code."""

    code: str
    filename: str = "snippet.py"


# ─── PostgreSQL Persistence ──────────────────────────────────────────────────

def _get_db_conn():
    if not DATABASE_URL or psycopg2 is None:
        return None
    return psycopg2.connect(DATABASE_URL, connect_timeout=3)


def _init_db() -> bool:
    conn = None
    try:
        conn = _get_db_conn()
        if conn is None:
            return False
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_runs (
                    id SERIAL PRIMARY KEY,
                    target TEXT NOT NULL,
                    scan_type TEXT NOT NULL,
                    total_files INTEGER NOT NULL DEFAULT 1,
                    avg_complexity REAL NOT NULL DEFAULT 0,
                    maintainability_index REAL NOT NULL DEFAULT 0,
                    security_smells INTEGER NOT NULL DEFAULT 0,
                    anti_patterns INTEGER NOT NULL DEFAULT 0,
                    sloc_total INTEGER NOT NULL DEFAULT 0,
                    findings JSONB NOT NULL DEFAULT '[]'::jsonb,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        if conn is not None:
            conn.close()


def _save_scan_run(
    target: str,
    scan_type: str,
    total_files: int,
    avg_complexity: float,
    maintainability_index: float,
    security_smells: int,
    anti_patterns: int,
    sloc_total: int,
    findings: list[dict[str, Any]],
) -> Optional[int]:
    conn = None
    try:
        conn = _get_db_conn()
        if conn is None:
            return None
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO scan_runs (
                    target, scan_type, total_files, avg_complexity,
                    maintainability_index, security_smells, anti_patterns,
                    sloc_total, findings
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                RETURNING id;
                """,
                (
                    target,
                    scan_type,
                    total_files,
                    float(avg_complexity),
                    float(maintainability_index),
                    int(security_smells),
                    int(anti_patterns),
                    int(sloc_total),
                    json.dumps(findings),
                ),
            )
            scan_id = cur.fetchone()[0]
        conn.commit()
        return scan_id
    except Exception:
        return None
    finally:
        if conn is not None:
            conn.close()


@app.on_event("startup")
def on_startup():
    _init_db()


# ─── Core Analysis Helpers ───────────────────────────────────────────────────

def _analyze_source(source_code: str, file_path: str) -> dict:
    """Run AST, complexity, anti-pattern, security, and maintainability analysis."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError as e:
        raise HTTPException(status_code=400, detail=f"Syntax error: {e}")

    complexity_metrics = _calculate_complexity(tree, source_code)
    anti_patterns = _detect_anti_patterns(tree, source_code)
    security_smells = _detect_security_smells(source_code)
    mi_score = mi_visit(source_code, multi=True) if source_code.strip() else 0

    return {
        "file_path": file_path,
        "complexity": complexity_metrics,
        "anti_patterns": anti_patterns,
        "security_smells": security_smells,
        "maintainability_index": round(mi_score, 2),
        "sloc": len(source_code.splitlines()),
    }


def _build_sarif(file_results: list[dict]) -> dict:
    """Build a SARIF 2.1.0 report dict from one or more file scan results."""
    rules: dict[str, dict] = {}
    results: list[dict] = []

    for f in file_results:
        uri = f["file_path"]
        avg_cc = f["complexity"].get("average_cyclomatic_complexity", 0)
        if avg_cc > 5:
            rule_id = "repolens/high-cyclomatic-complexity"
            rules.setdefault(
                rule_id,
                {
                    "id": rule_id,
                    "shortDescription": {"text": "High average cyclomatic complexity"},
                },
            )
            results.append(
                {
                    "ruleId": rule_id,
                    "level": "error" if avg_cc >= 15 else "warning",
                    "message": {
                        "text": f"Average cyclomatic complexity is {avg_cc:.2f} (threshold > 5)."
                    },
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": uri},
                                "region": {"startLine": 1},
                            }
                        }
                    ],
                }
            )

        for issue in f["security_smells"] + f["anti_patterns"]:
            rule_id = f"repolens/{issue.get('type', 'finding')}"
            rules.setdefault(
                rule_id,
                {
                    "id": rule_id,
                    "shortDescription": {"text": issue.get("message", rule_id)},
                },
            )
            sev = issue.get("severity", "warning")
            level = "error" if sev in ("critical", "error", "high") else "warning"
            results.append(
                {
                    "ruleId": rule_id,
                    "level": level,
                    "message": {"text": issue.get("message", "Issue detected")},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": uri},
                                "region": {"startLine": max(1, int(issue.get("line", 1)))},
                            }
                        }
                    ],
                }
            )

    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "RepoLens AI",
                        "version": "0.2.0",
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def _heuristic_advice(analysis: dict) -> list[dict]:
    """Generate deterministic refactoring advice when no LLM key is configured."""
    suggestions: list[dict] = []

    for smell in analysis["security_smells"]:
        stype = smell["type"]
        if stype == "hardcoded_secret":
            fix = "Move secrets to environment variables (`os.getenv(...)`) and load them via `.env` or a secrets manager."
        elif stype in ("eval_usage", "exec_usage"):
            fix = "Replace `eval()`/`exec()` with `ast.literal_eval()` for literals or an explicit dispatch dictionary."
        else:
            fix = "Pass command arguments as a list with `shell=False` to prevent shell injection."
        suggestions.append(
            {
                "title": smell["message"],
                "severity": smell["severity"],
                "line": smell["line"],
                "recommendation": fix,
            }
        )

    for pattern in analysis["anti_patterns"]:
        ptype = pattern["type"]
        if ptype == "long_parameter_list":
            fix = "Group related parameters into a `@dataclass` or Pydantic `BaseModel` to improve readability."
        elif ptype == "long_function":
            fix = "Extract logical sub-steps into smaller helper functions with clear single responsibilities."
        else:
            fix = "Flatten nested loops using early `continue`/`return`, comprehensions, or helper functions."
        suggestions.append(
            {
                "title": pattern["message"],
                "severity": pattern["severity"],
                "line": pattern["line"],
                "recommendation": fix,
            }
        )

    for fn in analysis["complexity"]["functions"]:
        if fn["cyclomatic_complexity"] >= 6:
            suggestions.append(
                {
                    "title": f"High complexity in `{fn['name']}()` (CC={fn['cyclomatic_complexity']})",
                    "severity": "warning" if fn["cyclomatic_complexity"] < 12 else "error",
                    "line": fn["line"],
                    "recommendation": "Use guard clauses (early returns) and split branching paths into dedicated helper functions.",
                }
            )

    if not suggestions:
        suggestions.append(
            {
                "title": "Code looks clean",
                "severity": "info",
                "line": 1,
                "recommendation": "No critical smells, anti-patterns, or high-complexity functions found.",
            }
        )

    return suggestions


def _try_llm_review(code: str, analysis: dict) -> Optional[str]:
    """Call OpenAI if OPENAI_API_KEY is set; return None otherwise."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        "Review this Python code concisely. List the top 3 concrete refactoring "
        "improvements based on these metrics: "
        f"avg_cc={analysis['complexity']['average_cyclomatic_complexity']}, "
        f"mi={analysis['maintainability_index']}, "
        f"anti_patterns={len(analysis['anti_patterns'])}, "
        f"security_smells={len(analysis['security_smells'])}.\n\n```python\n{code[:4000]}\n```"
    )
    body = json.dumps(
        {
            "model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 450,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except (urllib.error.URLError, KeyError, ValueError):
        return None


# ─── API Endpoints ───────────────────────────────────────────────────────────

@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint with live PostgreSQL status."""
    db_ok = False
    conn = None
    try:
        conn = _get_db_conn()
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
            db_ok = True
    except Exception:
        db_ok = False
    finally:
        if conn is not None:
            conn.close()

    return {
        "status": "healthy",
        "service": "repolens-engine",
        "database_connected": db_ok,
        "llm_configured": bool(os.getenv("OPENAI_API_KEY", "").strip()),
    }


@app.post("/scan/code", tags=["scan"])
async def scan_code(payload: CodeScanRequest):
    """Scan raw Python source code and persist run to PostgreSQL."""
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")
    result = _analyze_source(payload.code, payload.filename)
    findings = [
        {**issue, "file": payload.filename}
        for issue in result["security_smells"] + result["anti_patterns"]
    ]
    scan_id = _save_scan_run(
        target=payload.filename,
        scan_type="code",
        total_files=1,
        avg_complexity=result["complexity"]["average_cyclomatic_complexity"],
        maintainability_index=result["maintainability_index"],
        security_smells=len(result["security_smells"]),
        anti_patterns=len(result["anti_patterns"]),
        sloc_total=result["sloc"],
        findings=findings,
    )
    result["scan_id"] = scan_id
    return result


@app.post("/scan/file", tags=["scan"])
async def scan_file(file_path: str):
    """Scan a single file and persist run to PostgreSQL."""
    path = Path(file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
    source_code = path.read_text(encoding="utf-8")
    result = _analyze_source(source_code, file_path)
    findings = [
        {**issue, "file": path.name}
        for issue in result["security_smells"] + result["anti_patterns"]
    ]
    scan_id = _save_scan_run(
        target=file_path,
        scan_type="file",
        total_files=1,
        avg_complexity=result["complexity"]["average_cyclomatic_complexity"],
        maintainability_index=result["maintainability_index"],
        security_smells=len(result["security_smells"]),
        anti_patterns=len(result["anti_patterns"]),
        sloc_total=result["sloc"],
        findings=findings,
    )
    result["scan_id"] = scan_id
    return result


@app.post("/scan/repo", tags=["scan"])
async def scan_repo(repo_path: str):
    """Scan an entire repository and persist summary to PostgreSQL."""
    repo = Path(repo_path)
    if not repo.is_dir():
        raise HTTPException(status_code=404, detail=f"Directory not found: {repo_path}")

    results = []
    for file_path in sorted(repo.rglob("*.py")):
        try:
            source_code = file_path.read_text(encoding="utf-8")
            results.append(_analyze_source(source_code, str(file_path)))
        except Exception:
            continue

    total_files = len(results)
    avg_complexity = (
        sum(r["complexity"]["average_cyclomatic_complexity"] for r in results if r["complexity"])
        / total_files
        if total_files > 0
        else 0
    )
    avg_maintainability = (
        sum(r["maintainability_index"] for r in results) / total_files
        if total_files > 0
        else 0
    )
    total_anti_patterns = sum(len(r["anti_patterns"]) for r in results)
    total_security_smells = sum(len(r["security_smells"]) for r in results)
    sloc_total = sum(r["sloc"] for r in results)

    findings = [
        {**issue, "file": Path(r["file_path"]).name}
        for r in results
        for issue in r["security_smells"] + r["anti_patterns"]
    ]
    scan_id = _save_scan_run(
        target=repo_path,
        scan_type="repo",
        total_files=total_files,
        avg_complexity=round(avg_complexity, 2),
        maintainability_index=round(avg_maintainability, 2),
        security_smells=total_security_smells,
        anti_patterns=total_anti_patterns,
        sloc_total=sloc_total,
        findings=findings,
    )

    return {
        "scan_id": scan_id,
        "repository": repo_path,
        "total_files_analyzed": total_files,
        "average_complexity": round(avg_complexity, 2),
        "average_maintainability": round(avg_maintainability, 2),
        "total_anti_patterns": total_anti_patterns,
        "total_security_smells": total_security_smells,
        "sloc_total": sloc_total,
        "files": results,
    }


@app.post("/scan/code/sarif", tags=["sarif"])
async def scan_code_sarif(payload: CodeScanRequest):
    """Return a SARIF 2.1.0 report for submitted Python source code."""
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")
    result = _analyze_source(payload.code, payload.filename)
    return _build_sarif([result])


@app.post("/scan/repo/sarif", tags=["sarif"])
async def scan_repo_sarif(repo_path: str):
    """Return a SARIF 2.1.0 report for all Python files under repo_path."""
    repo = Path(repo_path)
    if not repo.is_dir():
        raise HTTPException(status_code=404, detail=f"Directory not found: {repo_path}")

    results = []
    for file_path in sorted(repo.rglob("*.py")):
        try:
            source_code = file_path.read_text(encoding="utf-8")
            results.append(_analyze_source(source_code, str(file_path)))
        except Exception:
            continue
    return _build_sarif(results)


@app.post("/review/code", tags=["review"])
async def review_code(payload: ReviewRequest):
    """Return structured refactoring advice (LLM when OPENAI_API_KEY is set, AST heuristics otherwise)."""
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")
    analysis = _analyze_source(payload.code, payload.filename)
    llm_summary = _try_llm_review(payload.code, analysis)
    return {
        "filename": payload.filename,
        "mode": "llm" if llm_summary else "heuristic",
        "llm_summary": llm_summary,
        "suggestions": _heuristic_advice(analysis),
        "analysis": analysis,
    }


@app.get("/scans", tags=["history"])
async def list_scans(limit: int = 20):
    """List recent scan runs persisted in PostgreSQL."""
    conn = None
    try:
        conn = _get_db_conn()
        if conn is None:
            return {"scans": [], "database_connected": False}
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, target, scan_type, total_files, avg_complexity,
                       maintainability_index, security_smells, anti_patterns,
                       sloc_total, findings, created_at
                FROM scan_runs
                ORDER BY created_at DESC
                LIMIT %s;
                """,
                (max(1, min(limit, 100)),),
            )
            rows = cur.fetchall()
        for row in rows:
            if row.get("created_at") is not None:
                row["created_at"] = row["created_at"].isoformat()
        return {"scans": rows, "database_connected": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn is not None:
            conn.close()


@app.delete("/scans/{scan_id}", tags=["history"])
async def delete_scan(scan_id: int):
    """Delete a saved scan run by ID."""
    conn = None
    try:
        conn = _get_db_conn()
        if conn is None:
            raise HTTPException(status_code=503, detail="Database unavailable.")
        with conn.cursor() as cur:
            cur.execute("DELETE FROM scan_runs WHERE id = %s RETURNING id;", (scan_id,))
            deleted = cur.fetchone()
        conn.commit()
        if not deleted:
            raise HTTPException(status_code=404, detail="Scan run not found.")
        return {"deleted_id": scan_id}
    finally:
        if conn is not None:
            conn.close()


# ─── Static AST Analysis Functions ───────────────────────────────────────────

def _calculate_complexity(tree: ast.AST, source: str) -> dict:
    """Calculate cyclomatic and cognitive complexity metrics."""

    class ComplexityVisitor(ast.NodeVisitor):
        def __init__(self):
            self.function_count = 0
            self.total_cyclomatic = 0
            self.total_cognitive = 0
            self.functions = []

        def visit_FunctionDef(self, node):
            cyclomatic = 1
            for child in ast.walk(node):
                if isinstance(
                    child,
                    (ast.If, ast.While, ast.For, ast.AsyncFor, ast.AsyncWith, ast.With),
                ):
                    cyclomatic += 1

            cognitive = self._calculate_cognitive(node, 0, 0)

            self.function_count += 1
            self.total_cyclomatic += cyclomatic
            self.total_cognitive += cognitive

            self.functions.append(
                {
                    "name": node.name,
                    "line": node.lineno,
                    "cyclomatic_complexity": cyclomatic,
                    "cognitive_complexity": cognitive,
                }
            )

            self.generic_visit(node)

        def _calculate_cognitive(self, node, current_cognitive, depth):
            if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.With, ast.Try)):
                current_cognitive += depth + 1
                next_depth = depth + 1
            else:
                next_depth = depth
            for child in ast.iter_child_nodes(node):
                current_cognitive = self._calculate_cognitive(child, current_cognitive, next_depth)
            return current_cognitive

    visitor = ComplexityVisitor()
    visitor.visit(tree)

    if visitor.function_count > 0:
        avg_cyclomatic = visitor.total_cyclomatic / visitor.function_count
        avg_cognitive = visitor.total_cognitive / visitor.function_count
    else:
        avg_cyclomatic = 0
        avg_cognitive = 0

    halstead = _calculate_halstead(source)

    return {
        "average_cyclomatic_complexity": round(avg_cyclomatic, 2),
        "average_cognitive_complexity": round(avg_cognitive, 2),
        "halstead_volume": round(halstead["volume"], 2),
        "halstead_difficulty": round(halstead["difficulty"], 2),
        "halstead_effort": round(halstead["effort"], 2),
        "estimated_debugging_time": (
            round(halstead["effort"] / 18.0, 2) if visitor.function_count > 0 else 0
        ),
        "functions": visitor.functions,
    }


def _calculate_halstead(source: str) -> dict:
    """Calculate Halstead volume and difficulty metrics."""
    tokens = re.findall(r"\b\w+\b|[^\w\s]", source)

    operators = set()
    operands = set()

    for token in tokens:
        if token in {
            "+",
            "-",
            "*",
            "/",
            "%",
            "==",
            "!=",
            "<",
            ">",
            "<=",
            ">=",
            "&&",
            "||",
            "!",
            "=",
        }:
            operators.add(token)
        else:
            operands.add(token)

    n1 = len(operators)
    n2 = len(operands)
    N = len(tokens)

    volume = N * (math.log2(n1 + n2) if n1 + n2 > 0 else 0)
    difficulty = (n1 / 2) * (N / n2) if n2 > 0 else 0
    effort = difficulty * volume

    return {
        "volume": volume,
        "difficulty": difficulty,
        "effort": effort,
    }


def _detect_anti_patterns(tree: ast.AST, source: str) -> list:
    """Detect anti-patterns in Python code."""
    patterns = []

    class AntiPatternVisitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node):
            if len(node.body) > 30:
                patterns.append(
                    {
                        "type": "long_function",
                        "message": f"Function '{node.name}' has {len(node.body)} statements (>30 recommended)",
                        "severity": "warning",
                        "line": node.lineno,
                    }
                )

            if len(node.args.args) > 5:
                patterns.append(
                    {
                        "type": "long_parameter_list",
                        "message": f"Function '{node.name}' has {len(node.args.args)} parameters (>5 recommended)",
                        "severity": "warning",
                        "line": node.lineno,
                    }
                )

            self._check_nesting(node, 0, patterns)
            self.generic_visit(node)

        def _check_nesting(self, node, depth, patterns):
            if isinstance(node, (ast.For, ast.While, ast.AsyncFor)):
                depth += 1
                if depth > 3:
                    patterns.append(
                        {
                            "type": "deeply_nested_loop",
                            "message": f"Loop nesting depth {depth} > 3",
                            "severity": "error",
                            "line": node.lineno,
                        }
                    )
            for child in ast.iter_child_nodes(node):
                self._check_nesting(child, depth, patterns)

    visitor = AntiPatternVisitor()
    visitor.visit(tree)

    return patterns


def _detect_security_smells(source: str) -> list:
    """Detect security smells in Python code."""
    patterns = []

    secret_patterns = [
        (r'(?i)api[_-]?key\s*=\s*["\'][^"\']{8,}["\']', "Hardcoded API key"),
        (r'(?i)password\s*=\s*["\'][^"\']{4,}["\']', "Hardcoded password"),
        (r'(?i)secret[_-]?key\s*=\s*["\'][^"\']{8,}["\']', "Hardcoded secret key"),
    ]

    for pattern, description in secret_patterns:
        if re.search(pattern, source):
            patterns.append(
                {
                    "type": "hardcoded_secret",
                    "message": description,
                    "severity": "critical",
                    "line": -1,
                }
            )

    if re.search(r"\beval\s*\(", source):
        patterns.append(
            {
                "type": "eval_usage",
                "message": "Use of eval() considered unsafe",
                "severity": "critical",
                "line": -1,
            }
        )

    if re.search(r"\bexec\s*\(", source):
        patterns.append(
            {
                "type": "exec_usage",
                "message": "Use of exec() considered unsafe",
                "severity": "critical",
                "line": -1,
            }
        )

    if re.search(r"subprocess\.\w+\(.*shell\s*=\s*True", source):
        patterns.append(
            {
                "type": "unsafe_subprocess",
                "message": "Unsafe subprocess with shell=True",
                "severity": "critical",
                "line": -1,
            }
        )

    return patterns


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
