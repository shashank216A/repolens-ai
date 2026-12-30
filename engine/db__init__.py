"""Database initialization and session management for CodePulse AI."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base

from .models import Repository, ScanRun, FileMetric, Finding, PullRequestAudit

# Base class for SQLAlchemy models
Base = declarative_base()

# Database engine
engine = None
SessionLocal = None


def init_db(database_url: str = "sqlite:///./repolens_ai.db") -> None:
    """Initialize the database engine and create tables."""
    global engine, SessionLocal
    
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False} if "sqlite" in database_url else {},
        echo=False,
    )
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Create session factory
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Session:
    """Get a database session."""
    if SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return SessionLocal()


# Dependency for FastAPI
def get_db_dependency() -> Session:
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()