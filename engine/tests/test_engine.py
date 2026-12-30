"""Unit tests for CodePulse AI engine."""

import ast
import json
import pytest

from engine.main import (
    scan_file,
    scan_repo,
    _calculate_complexity,
    _calculate_halstead,
    _detect_anti_patterns,
    _detect_security_smells,
)


class TestComplexityMetrics:
    """Test complexity calculation functionality."""

    def test_calculate_cyclomatic_complexity(self):
        """Test cyclomatic complexity calculation."""
        code = """
def complex_function(x):
    if x > 0:
        if x > 1:
            return x
        else:
            return -x
    return 0
"""
        tree = ast.parse(code)
        metrics = _calculate_complexity(tree, code)
        
        assert "average_cyclomatic_complexity" in metrics
        assert "average_cognitive_complexity" in metrics
        assert "halstead_volume" in metrics
        assert "halstead_difficulty" in metrics
        assert "halstead_effort" in metrics

    def test_simple_function(self):
        """Test simple function has low complexity."""
        code = "def simple_func():\\n    return 42"
        tree = ast.parse(code)
        metrics = _calculate_complexity(tree, code)
        
        # Simple function should have complexity 1
        assert metrics["average_cyclomatic_complexity"] >= 1

    def test_halstead_metrics(self):
        """Test Halstead metrics calculation."""
        code = "x = a + b * c"
        tree = ast.parse(code)
        halstead = _calculate_halstead(code)
        
        assert "volume" in halstead
        assert "difficulty" in halstead
        assert "effort" in halstead
        assert halstead["volume"] > 0


class TestAntiPatterns:
    """Test anti-pattern detection."""

    def test_long_function_detection(self):
        """Test long function detection."""
        code = "def long_func():\\n    x = 1\\n    y = 2\\n    # ... 40 more lines"
        code_full = "\\n".join([code.strip()] * 3)  # Make it longer
        tree = ast.parse(code_full)
        patterns = _detect_anti_patterns(tree, code_full)
        
        long_func_patterns = [p for p in patterns if p["type"] == "long_function"]
        assert len(long_func_patterns) > 0

    def test_long_parameter_list(self):
        """Test long parameter list detection."""
        code = "def func_with_many_params(a, b, c, d, e, f, g):\\n    pass"
        tree = ast.parse(code)
        patterns = _detect_anti_patterns(tree, code)
        
        long_param_patterns = [p for p in patterns if p["type"] == "long_parameter_list"]
        assert len(long_param_patterns) > 0

    def test_deeply_nested_loops(self):
        """Test deeply nested loop detection."""
        code = """
def nested_loops():
    for i in range(10):
        for j in range(10):
            for k in range(10):
                pass
"""
        tree = ast.parse(code)
        patterns = _detect_anti_patterns(tree, code)
        
        nested_loop_patterns = [p for p in patterns if p["type"] == "deeply_nested_loop"]
        assert len(nested_loop_patterns) > 0


class TestSecuritySmells:
    """Test security smell detection."""

    def test_hardcoded_secret_detection(self):
        """Test hardcoded secret detection."""
        code = "api_key = 'abc123def456ghi789'"
        patterns = _detect_security_smells(code)
        
        secret_patterns = [p for p in patterns if p["type"] == "hardcoded_secret"]
        assert len(secret_patterns) > 0

    def test_eval_detection(self):
        """Test eval() detection."""
        code = "result = eval('x + 1')"
        patterns = _detect_security_smells(code)
        
        eval_patterns = [p for p in patterns if p["type"] == "eval_usage"]
        assert len(eval_patterns) > 0

    def test_no_false_positives_clean_code(self):
        """Test that clean code doesn't trigger false positives."""
        code = "def clean_function():\\n    result = x + y\\n    return result"
        patterns = _detect_security_smells(code)
        
        # Should have no security issues
        critical_patterns = [p for p in patterns if p["severity"] == "critical"]
        assert len(critical_patterns) == 0


class TestScanFile:
    """Test file scanning functionality."""

    def test_scan_valid_python(self, tmp_path):
        """Test scanning a valid Python file."""
        file_path = tmp_path / "test_simple.py"
        file_path.write_text("def hello():\n    return 'world'\n")
        
        result = scan_file(str(file_path))
        assert "file_path" in result
        assert "complexity" in result
        assert "maintainability_index" in result

    def test_scan_invalid_syntax(self, tmp_path):
        """Test scanning a file with syntax errors."""
        file_path = tmp_path / "test_bad.py"
        file_path.write_text("def invalid:\n    pass )")
        
        with pytest.raises(Exception):
            scan_file(str(file_path))

    def test_scan_repo(self, tmp_path):
        """Test repository scanning."""
        # Create test files
        dir_path = tmp_path / "project"
        dir_path.mkdir()
        
        (dir_path / "main.py").write_text("def func(): return 1\n")
        (dir_path / "utils.py").write_text("def helper(): return 2\n")
        
        result = scan_repo(str(dir_path))
        assert result["total_files_analyzed"] >= 1
        assert "total_anti_patterns" in result
        assert "total_security_smells" in result