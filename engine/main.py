"""Main FastAPI application for CodePulse AI engine."""

import ast
import math
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from radon.metrics import mi_visit

app = FastAPI(
    title="CodePulse AI Engine",
    description="AI-Powered Code Review & Complexity Auditor",
    version="0.1.0",
)

# CORS middleware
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


@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "codepulse-engine"}


@app.post("/scan/code", tags=["scan"])
async def scan_code(payload: CodeScanRequest):
    """Scan raw Python source code submitted in the request body."""
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")
    return _analyze_source(payload.code, payload.filename)


@app.post("/scan/file", tags=["scan"])
async def scan_file(file_path: str):
    """Scan a single file for complexity metrics and issues."""
    try:
        path = Path(file_path)
        if not path.is_file():
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        source_code = path.read_text(encoding="utf-8")
        return _analyze_source(source_code, file_path)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/scan/repo", tags=["scan"])
async def scan_repo(repo_path: str):
    """Scan an entire repository for metrics and issues."""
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

    return {
        "repository": repo_path,
        "total_files_analyzed": total_files,
        "average_complexity": round(avg_complexity, 2),
        "average_maintainability": round(avg_maintainability, 2),
        "total_anti_patterns": total_anti_patterns,
        "total_security_smells": total_security_smells,
        "files": results,
    }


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


api_router = None

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
