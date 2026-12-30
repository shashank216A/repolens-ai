"""SARIF 2.1.0 generator for CodePulse AI findings."""

import json
import os
from typing import List, Dict, Any


def compute_file_sha256(file_path: str) -> str:
    """Compute SHA256 hash of a file."""
    import hashlib
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def analyze_python_file(file_path: str) -> Dict[str, Any]:
    """Run analysis on a Python file and return findings."""
    from engine.main import (
        _calculate_complexity,
        _detect_anti_patterns,
        _detect_security_smells,
    )
    
    try:
        import ast
        with open(file_path, "r", encoding="utf-8") as f:
            source = f.read()
        tree = ast.parse(source)
        
        complexity = _calculate_complexity(tree, source)
        anti_patterns = _detect_anti_patterns(tree, source)
        security_smells = _detect_security_smells(source)
        
        return {
            "complexity": complexity,
            "anti_patterns": anti_patterns,
            "security_smells": security_smells,
        }
    except Exception as e:
        logger.warning(f"Failed to analyze {file_path}: {e}")
        return {"complexity": {}, "anti_patterns": [], "security_smells": []}


def generate_sarif_from_repo(repo_path: str, output_path: str = "sarif/report.sarif") -> None:
    """Generate SARIF report for an entire repository."""
    import hashlib
    import ast
    from pathlib import Path
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    sarif_results = []
    seen_rules = set()
    
    # Analyze Python files
    py_files = list(Path(repo_path).rglob("*.py"))
    
    for file_path in py_files[:50]:  # Limit for performance
        file_sha256 = compute_file_sha256(str(file_path))
        results = analyze_python_file(str(file_path))
        
        # Add complexity findings
        if results["complexity"].get("average_cyclomatic_complexity", 0) > 5:
            avg_cc = results["complexity"]["average_cyclomatic_complexity"]
            sarif_results.append({
                "ruleId": "high-cyclomatic-complexity",
                "level": "warning" if avg_cc < 15 else "error",
                "message": {
                    "text": f"High cyclomatic complexity: {avg_cc:.1f}"
                },
                "locations": [{
                    "physical_location": {
                        "artifact_location": {
                            "uri": str(file_path),
                        },
                        "region": {
                            "start_line": 1,  # Simplified - would need precise tracking
                        },
                    },
                }],
            })
            seen_rules.add("high-cyclomatic-complexity")
        
        # Add anti-pattern findings
        for pattern in results["anti_patterns"][:3]:  # Top 3 per file
            rule_id = f"anti-pattern-{pattern.get('type', 'unknown')}"
            if rule_id not in seen_rules:
                sarif_results.append({
                    "ruleId": rule_id,
                    "level": "error" if pattern.get("severity") in ("critical", "high") else "warning",
                    "message": {
                        "text": pattern.get("message", "Anti-pattern detected")
                    },
                    "locations": [{
                        "physical_location": {
                            "artifact_location": {
                                "uri": str(file_path),
                            },
                            "region": {
                                "start_line": pattern.get("line", 1),
                            },
                        },
                    }],
                })
                seen_rules.add(rule_id)
        
        # Add security smell findings
        for smell in results["security_smells"][:3]:  # Top 3 per file
            rule_id = f"security-{smell.get('type', 'unknown')}"
            if rule_id not in seen_rules:
                level = "error" if smell.get("severity") == "critical" else "warning"
                sarif_results.append({
                    "ruleId": rule_id,
                    "level": level,
                    "message": {
                        "text": smell.get("message", "Security smell detected")
                    },
                    "locations": [{
                        "physical_location": {
                            "artifact_location": {
                                "uri": str(file_path),
                            },
                            "region": {
                                "start_line": smell.get("line", 1),
                            },
                        },
                    }],
                })
                seen_rules.add(rule_id)
    
    # Build SARIF report
    report = {
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "CodePulse AI",
                    "informationUri": "https://github.com/shashank216A/repolens-ai",
                }
            },
            "results": sarif_results,
        }],
    }
    
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"SARIF report generated: {output_path} ({len(sarif_results)} results)")


if __name__ == "__main__":
    import sys
    repo_path = sys.argv[1] if len(sys.argv) > 1 else "."
    generate_sarif_from_repo(repo_path)