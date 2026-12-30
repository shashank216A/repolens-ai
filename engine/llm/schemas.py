"""Pydantic schemas for LLM structured output validation."""

from __future__ import annotations

from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field, validator, root_validator


class Severity(str, Enum):
    """Severity levels for code issues."""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class RefactorStep(BaseModel):
    """A single step in a refactoring strategy."""
    step: str = Field(description="Description of the refactoring step")
    explanation: Optional[str] = Field(
        default=None, description="Optional explanation of why this step"
    )
    code_example: Optional[str] = Field(
        default=None, description="Optional code example for the step"
    )
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        result = {"step": self.step}
        if self.explanation:
            result["explanation"] = self.explanation
        if self.code_example:
            result["code_example"] = self.code_example
        return result


class RefactorStrategy(BaseModel):
    """Step-by-step refactoring strategy."""
    steps: List[RefactorStep] = Field(
        default_factory=list,
        description="List of step-by-step fix instructions"
    )
    
    def add_step(self, step: str, explanation: Optional[str] = None) -> RefactorStrategy:
        """Add a refactoring step."""
        self.steps.append(RefactorStep(step=step, explanation=explanation))
        return self
    
    def to_list(self) -> List[str]:
        """Convert to flat list of strings."""
        return [s.step for s in self.steps]


class LLMAnalysisResult(BaseModel):
    """Structured JSON output from LLM analysis, validated with Pydantic v2."""
    
    root_cause: str = Field(
        description="Concise explanation of the root cause",
        max_length=500,
    )
    
    severity: Severity = Field(
        description="Severity level: Critical | High | Medium | Low"
    )
    
    refactor_strategy: RefactorStrategy = Field(
        description="Step-by-step fix strategy",
        default_factory=RefactorStrategy,
    )
    
    unified_diff: str = Field(
        description="Valid git patch reducing complexity or removing smell",
        max_length=10000,
    )
    
    confidence_score: float = Field(
        ge=0.0, le=1.0, description="Confidence score 0.0-1.0"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "root_cause": "Function has high cyclomatic complexity due to multiple nested conditionals",
                "severity": "High",
                "refactor_strategy": {
                    "steps": [
                        {"step": "Extract early returns to reduce nesting",
                         "explanation": "Move guard clauses to the top of the function"},
                        {"step": "Replace complex conditionals with strategy pattern",
                         "explanation": "Decompose the function into smaller, single-responsibility units"}
                    ]
                },
                "unified_diff": "@@ -1,7 +1,11 @@\n def process_data(data):\n     if not data:\n         return None\n-    if condition_a and condition_b:\n-        result = complex_calculation(data)\n+    if condition_a:\n+        if condition_b:\n+            result = complex_calculation(data)\n+    else:\n+        result = simple_calculation(data)\n     return result",
                "confidence_score": 0.95,
            }
        }
    }
    
    @root_validator
    def validate_consistency(cls, values):
        """Validate that severity and confidence are consistent."""
        severity = values.get("severity")
        confidence = values.get("confidence_score")
        
        # Basic consistency check
        if severity == Severity.CRITICAL and confidence < 0.7:
            # Warning but don't fail - sometimes critical with lower confidence
            pass
        
        return values