"""SQLAlchemy models for CodePulse AI persistence layer."""

from datetime import datetime, timezone
from . import db  # Will be initialized in main engine module

from sqlalchemy import (
    String,
    Integer,
    Float,
    DateTime,
    Text,
    Boolean,
    JSON,
    Index,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Repository(db.Base):
    """Repository model - tracks analyzed repositories."""
    
    __tablename__ = "repositories"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    language: Mapped[str] = mapped_column(String(50), nullable=False)  # Python, JS, TS, etc.
    stars: Mapped[int] = mapped_column(Integer, default=0)
    fork_count: Mapped[int] = mapped_column(Integer, default=0)
    primary_language: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_scanned: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    scan_frequency: Mapped[str] = mapped_column(String(20), default="weekly")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
    )
    
    # Relationships
    scan_runs: Mapped[list["ScanRun"]] = relationship(
        "ScanRun", back_populates="repository", cascade="all, delete-orphan"
    )
    pull_request_audits: Mapped[list["PullRequestAudit"]] = relationship(
        "PullRequestAudit", back_populates="repository", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_repositories_full_name", "full_name"),
        Index("ix_repositories_last_scanned", "last_scanned"),
        Index("ix_repositories_is_active", "is_active"),
    )


class ScanRun(db.Base):
    """ScanRun model - tracks individual scan executions."""
    
    __tablename__ = "scan_runs"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    scan_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "initial", "incremental", "full"
    trigger: Mapped[str] = mapped_column(String(30), nullable=False)  # "webhook", "cron", "manual"
    commit_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    branch: Mapped[str] = mapped_column(String(100), nullable=False, default="main")
    
    # Metrics summary
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    avg_complexity: Mapped[float] = mapped_column(Float, default=0.0)
    max_complexity: Mapped[float] = mapped_column(Float, default=0.0)
    maintainability_index: Mapped[float] = mapped_column(Float, default=100.0)
    sloc_total: Mapped[int] = mapped_column(Integer, default=0)
    
    # Findings summary
    security_smells: Mapped[int] = mapped_column(Integer, default=0)
    critical_security: Mapped[int] = mapped_column(Integer, default=0)
    anti_patterns: Mapped[int] = mapped_column(Integer, default=0)
    high_complexity_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Status
    status: Mapped[str] = mapped_column(String(20), default="running")  # running, completed, failed
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Relationships
    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="scan_runs"
    )
    
    __table_args__ = (
        Index("ix_scan_runs_repository", "repository_id"),
        Index("ix_scan_runs_started", "started_at"),
        Index("ix_scan_runs_status", "status"),
    )


class FileMetric(db.Base):
    """FileMetric model - stores per-file metrics for trend analysis."""
    
    __tablename__ = "file_metrics"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    scan_run_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    repository_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Size & complexity metrics
    sloc: Mapped[int] = mapped_column(Integer, default=0)
    complexity_cyclomatic: Mapped[float] = mapped_column(Float, default=0.0)
    complexity_cognitive: Mapped[float] = mapped_column(Float, default=0.0)
    complexity_npath: Mapped[float] = mapped_column(Float, default=0.0)
    maintainability_index: Mapped[float] = mapped_column(Float, default=100.0)
    halstead_volume: Mapped[float] = mapped_column(Float, default=0.0)
    halstead_difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    halstead_effort: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Quality metrics
    afferent_coupling: Mapped[int] = mapped_column(Integer, default=0)
    efferent_coupling: Mapped[int] = mapped_column(Integer, default=0)
    lcom4: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Detection flags
    is_god_class: Mapped[bool] = mapped_column(Boolean, default=False)
    has_long_parameter_list: Mapped[bool] = mapped_column(Boolean, default=False)
    has_deep_nesting: Mapped[bool] = mapped_column(Boolean, default=False)
    has_eval_exec: Mapped[bool] = mapped_column(Boolean, default=False)
    has_hardcoded_secrets: Mapped[bool] = mapped_column(Boolean, default=False)
    has_unclosed_files: Mapped[bool] = mapped_column(Boolean, default=False)
    has_bare_except: Mapped[bool] = mapped_column(Boolean, default=False)
    has_mutable_defaults: Mapped[bool] = mapped_column(Boolean, default=False)
    has_shadowed_variables: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Type hints
    has_type_hints: Mapped[bool] = mapped_column(Boolean, default=False)
    has_docstrings: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Status
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    
    # Relationships
    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="file_metrics"
    )
    scan_run: Mapped["ScanRun"] = relationship(
        "ScanRun", back_populates="file_metrics"
    )
    
    __table_args__ = (
        Index("ix_file_metrics_repo_path", "repository_id", "file_path"),
        Index("ix_file_metrics_complexity", "complexity_cyclomatic"),
        Index("ix_file_metrics_mi", "maintainability_index"),
        Index("ix_file_metrics_scan", "scan_run_id"),
    )


class Finding(db.Base):
    """Finding model - individual code issues found during scanning."""
    
    __tablename__ = "findings"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    scan_run_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    repository_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Finding details
    finding_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "complexity", "security", "anti-pattern"
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # "critical", "high", "medium", "low"
    rule_id: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g., "R101", "R103"
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False)
    
    # Location
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    column_number: Mapped[int] = mapped_column(Integer, default=1)
    end_line: Mapped[int] = mapped_column(Integer, nullable=True)
    end_column: Mapped[int] = mapped_column(Integer, default=1)
    
    # Description
    message: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    pydantic_validated: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Fix information
    unified_diff: Mapped[str | None] = mapped_column(Text, nullable=True)
    refactor_strategy: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Resolution
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    
    # Timing
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    
    # Relationships
    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="findings"
    )
    scan_run: Mapped["ScanRun"] = relationship(
        "ScanRun", back_populates="findings"
    )
    
    __table_args__ = (
        Index("ix_findings_repo_type", "repository_id", "finding_type"),
        Index("ix_findings_severity", "severity"),
        Index("ix_findings_line", "line_number"),
        Index("ix_findings_resolved", "is_resolved"),
        Index("ix_findings_scan", "scan_run_id"),
    )


class PullRequestAudit(db.Base):
    """PullRequestAudit model - stores PR audit results for history."""
    
    __tablename__ = "pull_request_audits"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        Integer, 
        nullable=False,
        index=True,
    )
    pr_number: Mapped[int] = mapped_column(Integer, nullable=False)
    pr_title: Mapped[str] = mapped_column(String(300), nullable=False)
    pr_branch: Mapped[str] = mapped_column(String(100), nullable=False)
    pr_base_branch: Mapped[str] = mapped_column(String(100), nullable=False, default="main")
    
    # Audit metrics
    complexity_delta: Mapped[float] = mapped_column(Float, default=0.0)
    security_smells: Mapped[int] = mapped_column(Integer, default=0)
    critical_security: Mapped[int] = mapped_column(Integer, default=0)
    anti_patterns: Mapped[int] = mapped_column(Integer, default=0)
    maintainability_index: Mapped[float] = mapped_column(Float, default=100.0)
    
    # Gate status
    gate_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    gate_issues: Mapped[str] = mapped_column(Text, nullable=True)  # JSON string of issues
    
    # AI analysis
    ai_comments_count: Mapped[int] = mapped_column(Integer, default=0)
    ai_confidence_average: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Timing
    audited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    diff_processing_time: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Relationships
    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="pull_request_audits"
    )
    
    __table_args__ = (
        Index("ix_pull_request_audits_pr", "pr_number"),
        Index("ix_pull_request_audits_repo", "repository_id"),
        Index("ix_pull_request_audits_audited", "audited_at"),
        Index("ix_pull_request_audits_gate", "gate_passed"),
    )