"""Quick test of Phase 1 engine functionality."""
import ast
from engine.main import _calculate_complexity, _detect_security_smells, _detect_anti_patterns

code = """
def process_data(data, config):
    if data:
        if config.get("mode") == "fast":
            result = data["value"] * 2
        else:
            result = data["value"] * 4
    return result
"""

tree = ast.parse(code)
complexity = _calculate_complexity(tree, code)
print(f"Cyclomatic complexity: {complexity['average_cyclomatic_complexity']}")
print(f"Cognitive complexity: {complexity['average_cognitive_complexity']}")

patterns = _detect_security_smells(code)
print(f"Security patterns: {len(patterns)}")

patterns = _detect_anti_patterns(tree, code)
print(f"Anti-patterns: {len(patterns)}")