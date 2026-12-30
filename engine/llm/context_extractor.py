"""Context window optimizer: extracts only flagged AST nodes + imports."""

from __future__ import annotations

import ast
import json
from typing import Optional, Dict, Any, List, Set
from dataclasses import dataclass


@dataclass
class CodeContext:
    """Represents extracted code context for LLM analysis."""
    file_path: str
    function_name: Optional[str] = None
    class_name: Optional[str] = None
    imports: List[str] = None
    type_annotations: List[str] = None
    source_lines: List[str] = None
    line_range: tuple = None  # (start_line, end_line)
    
    def __post_init__(self):
        if self.imports is None:
            self.imports = []
        if self.type_annotations is None:
            self.type_annotations = []
        if self.source_lines is None:
            self.source_lines = []
    
    def to_bytes(self) -> bytes:
        """Convert context to bytes for LLM transmission."""
        context_dict = {
            "file_path": self.file_path,
            "function_name": self.function_name,
            "class_name": self.class_name,
            "imports": self.imports,
            "type_annotations": self.type_annotations,
            "source_lines": self.source_lines,
            "line_range": self.line_range,
        }
        return json.dumps(context_dict).encode("utf-8")
    
    @property
    def estimated_tokens(self) -> int:
        """Estimate token count for the context."""
        total_chars = sum(len(line) for line in self.source_lines)
        # Rough estimate: 1 token ≈ 4 characters
        return max(1, total_chars // 4 + len(self.imports) * 20)


class ASTContextExtractor:
    """Extracts minimal code context around flagged AST nodes."""
    
    def __init__(self, source_code: str):
        self.source_code = source_code
        self.tree = ast.parse(source_code)
        self.all_imports: Set[str] = set()
        self._collect_imports()
    
    def _collect_imports(self) -> None:
        """Collect all import statements from the file."""
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.all_imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    self.all_imports.add(f"from {node.module} import {', '.join(alias.name for alias in node.names)}")
    
    def extract_around_node(
        self,
        node: ast.AST,
        context_lines: int = 10,
        include_imports: bool = True,
    ) -> CodeContext:
        """Extract code context around a specific AST node."""
        line_num = getattr(node, 'lineno', 1)
        end_line = getattr(node, 'end_lineno', line_num)
        
        # Calculate source line range
        all_lines = self.source_code.splitlines()
        start_line = max(0, line_num - context_lines - 1)
        end_line = min(len(all_lines), end_line + context_lines)
        
        source_lines = all_lines[start_line:end_line]
        
        # Collect imports from the beginning of the file up to our context
        if include_imports:
            import_start = 0
            import_end = start_line + 1  # Include imports before our function
            import_lines = all_lines[import_import_start:import_import_end]
            # Simple heuristic: collect lines that look like imports
            for line in import_lines:
                stripped = line.strip()
                if stripped.startswith('import ') or stripped.startswith('from '):
                    self.imports.add(stripped)
        
        # Extract type annotations from the node and its children
        type_annotations = self._extract_type_annotations(node)
        
        return CodeContext(
            file_path="",  # Will be set by caller
            function_name=getattr(node, 'name', None),
            class_name=getattr(node, 'name', None) if isinstance(node, (ast.ClassDef, ast.FunctionDef)) else None,
            imports=list(self.all_imports) if include_imports else [],
            type_annotations=type_annotations,
            source_lines=source_lines,
            line_range=(line_num, end_line),
        )
    
    def _extract_type_annotations(self, node: ast.AST) -> List[str]:
        """Extract type annotations from a node and its children."""
        annotations = []
        
        for child in ast.walk(node):
            # Collect function signatures with annotations
            if isinstance(child, ast.FunctionDef):
                ann = ast.dump(child.returns) if child.returns else "unannotated"
                annotations.append(f"{child.name}({ann})")
            elif isinstance(child, ast.AnnAssign):
                ann = ast.dump(child.annotation) if child.annotation else "unannotated"
                target = child.target.id if hasattr(child.target, 'id') else str(child.target)
                annotations.append(f"{target}: {ann}")
            elif isinstance(child, ast.ClassDef):
                annotations.append(f"class {child.name}")
        
        return list(set(annotations))  # Remove duplicates
    
    def extract_function_context(
        self,
        function_name: str,
        class_name: Optional[str] = None,
        context_lines: int = 15,
    ) -> CodeContext:
        """Extract context for a specific function, including surrounding imports."""
        # Find the function node
        target_node = None
        
        for node in ast.walk(self.tree):
            if isinstance(node, ast.FunctionDef) and node.name == function_name:
                target_node = node
                break
            # Also check if it's inside a class
            if (class_name and isinstance(node, ast.FunctionDef) 
                    and self._is_in_class(node, class_name)):
                target_node = node
                break
        
        if not target_node:
            raise ValueError(f"Function '{function_name}' not found in source")
        
        return self.extract_around_node(target_node, context_lines=context_lines)
    
    def _is_in_class(self, node: ast.AST, class_name: str) -> bool:
        """Check if a node is inside a class with the given name."""
        for parent in ast.walk(self.tree):
            if isinstance(parent, ast.ClassDef) and parent.name == class_name:
                # Check if node is a descendant of this class
                for child in ast.walk(parent):
                    if child is node:
                        return True
        return False
    
    def extract_class_context(
        self,
        class_name: str,
        context_lines: int = 20,
    ) -> CodeContext:
        """Extract context for a specific class."""
        # Find the class node
        target_node = None
        
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                target_node = node
                break
        
        if not target_node:
            raise ValueError(f"Class '{class_name}' not found in source")
        
        return self.extract_around_node(target_node, context_lines=context_lines)