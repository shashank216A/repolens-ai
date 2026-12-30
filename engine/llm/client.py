"""Provider-agnostic LLM client for CodePulse AI."""

from __future__ import annotations

import os
import time
import json
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, Field, validator

logger = logging.getLogger(__name__)


# ─── LLM Provider Configuration ─────────────────────────────────────────────

@dataclass
class LLMConfig:
    """Configuration for LLM provider."""
    provider: str  # "openai", "gemini", "local"
    api_key: Optional[str] = None
    endpoint: Optional[str] = None
    model: str = "gpt-4o-mini"
    max_tokens: int = 4096
    temperature: float = 0.0
    timeout: int = 60
    max_retries: int = 3
    base_delay: float = 1.0  # seconds


def load_config() -> LLMConfig:
    """Load LLM configuration from environment variables."""
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    
    return LLMConfig(
        provider=provider,
        api_key=os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY"),
        endpoint=os.getenv("LLM_ENDPOINT"),
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.0")),
        timeout=int(os.getenv("LLM_TIMEOUT", "60")),
        max_retries=int(os.getenv("LLM_MAX_RETRIES", "3")),
        base_delay=float(os.getenv("LLM_BASE_DELAY", "1.0")),
    )


# ─── Structured Output Schemas ──────────────────────────────────────────────

class Severity(str, Enum):
    """Severity levels for code issues."""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class RefactorStrategy(BaseModel):
    """Step-by-step refactoring strategy."""
    steps: List[str] = Field(default_factory=list, description="Step-by-step fix instructions")
    
    def add_step(self, step: str) -> RefactorStrategy:
        """Add a refactoring step."""
        self.steps.append(step)
        return self
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {"steps": self.steps}


class LLMAnalysisResult(BaseModel):
    """Structured JSON output from LLM analysis."""
    root_cause: str = Field(description="Concise explanation of the root cause")
    severity: Severity = Field(description="Severity level: Critical | High | Medium | Low")
    refactor_strategy: RefactorStrategy = Field(
        description="Step-by-step fix strategy"
    )
    unified_diff: str = Field(
        description="Valid git patch reducing complexity or removing smell"
    )
    confidence_score: float = Field(
        ge=0.0, le=1.0, description="Confidence score 0.0-1.0"
    )
    
    @validator('confidence_score')
    def validate_confidence(cls, v):
        """Validate confidence score is between 0 and 1."""
        if not 0.0 <= v <= 1.0:
            raise ValueError('Confidence score must be between 0.0 and 1.0')
        return v


# ─── Abstract LLM Client ─────────────────────────────────────────────────────

class BaseLLMClient(ABC):
    """Abstract base class for LLM providers."""
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate text from the LLM."""
        pass
    
    @abstractmethod
    async def analyze_code(
        self,
        code_context: str,
        rule_description: str,
    ) -> LLMAnalysisResult:
        """Analyze code and return structured results."""
        pass


# ─── OpenAI-Compatible Client ────────────────────────────────────────────────

class OpenAILLMClient(BaseLLMClient):
    """OpenAI-compatible LLM client (works with OpenAI, Gemini via proxy, local gateways)."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            timeout=config.timeout,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._request_count = 0
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *exc_info):
        await self._client.aclose()
    
    async def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate text from OpenAI-compatible endpoint."""
        max_tokens = max_tokens or self.config.max_tokens
        temperature = temperature if temperature is not None else self.config.temperature
        
        payload = {
            "model": self.config.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        
        # Build endpoint URL
        if self.config.endpoint:
            base_url = self.config.endpoint
        elif self.config.provider == "openai":
            base_url = "https://api.openai.com/v1"
        elif self.config.provider == "gemini":
            base_url = "https://generativelanguage.googleapis.com/v1beta"
        else:
            base_url = "https://api.openai.com/v1"
        
        url = f"{base_url}/chat/completions"
        headers = {}
        
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        
        delay = self.config.base_delay
        
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await self._client.post(
                    url,
                    json=payload,
                    headers=headers,
                )
                
                if response.status_code == 429:
                    # Rate limited - exponential backoff
                    wait_time = delay * (2 ** attempt)
                    logger.warning(f"Rate limited, waiting {wait_time}s (attempt {attempt + 1})")
                    await asyncio.sleep(wait_time)
                    continue
                
                if response.status_code != 200:
                    logger.error(f"LLM API error: {response.status_code} - {response.text}")
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(delay)
                        continue
                    raise Exception(f"LLM API returned status {response.status_code}")
                
                result = response.json()
                choices = result.get("choices", [])
                if choices and choices[0].get("message"):
                    content = choices[0]["message"]["content"]
                    self._request_count += 1
                    return content
                else:
                    raise Exception("Unexpected response format from LLM")
                    
            except httpx.TimeoutException:
                logger.warning(f"LLM request timeout (attempt {attempt + 1})")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(delay)
                    continue
                raise
            except Exception as e:
                logger.error(f"LLM request error: {e}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(delay * (2 ** attempt))
                    continue
                raise
        
        raise Exception("Max retries exceeded for LLM request")
    
    async def analyze_code(
        self,
        code_context: str,
        rule_description: str,
    ) -> LLMAnalysisResult:
        """Analyze code and return structured LLM results."""
        prompt = f"""You are CodePulse AI, a code review assistant. Analyze the following code and provide structured feedback.

CODE CONTEXT:
{code_context}

RULE TO CHECK: {rule_description}

Please provide your analysis in valid JSON with these exact fields:
- "root_cause": a concise explanation of why this issue occurs
- "severity": "Critical", "High", "Medium", or "Low"
- "refactor_strategy": a list of step-by-step fix instructions
- "unified_diff": a valid git patch that would fix this issue
- "confidence_score": a float between 0.0 and 1.0

Return ONLY the JSON, no surrounding text."""

        raw_response = await self.generate(prompt)
        
        # Try to parse the JSON response
        try:
            # Extract JSON from response (in case there's surrounding text)
            start_idx = raw_response.index('{')
            end_idx = raw_response.rfind('}') + 1
            json_str = raw_response[start_idx:end_idx]
            result = json.loads(json_str)
            
            # Validate with Pydantic
            analyzed = LLMAnalysisResult(
                root_cause=result["root_cause"],
                severity=Severity(result["severity"]),
                refactor_strategy=RefactorStrategy(steps=result["refactor_strategy"]["steps"]),
                unified_diff=result["unified_diff"],
                confidence_score=result["confidence_score"],
            )
            return analyzed
            
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error(f"Failed to parse LLM response: {e}")
            logger.error(f"Raw response: {raw_response[:500]}")
            # Return a default/fallback result
            return LLMAnalysisResult(
                root_cause="Failed to parse LLM response",
                severity=Severity.LOW,
                refactor_strategy=RefactorStrategy(steps=["Review code manually"]),
                unified_diff="",
                confidence_score=0.0,
            )


# ─── Gemini Client ──────────────────────────────────────────────────────────

class GeminiLLMClient(BaseLLMClient):
    """Gemini API client."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = httpx.AsyncClient(timeout=config.timeout)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *exc_info):
        await self._client.aclose()
    
    async def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate text from Gemini API."""
        max_tokens = max_tokens or self.config.max_tokens
        temperature = temperature if temperature is not None else self.config.temperature
        
        # Gemini uses a different API format
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.config.model}:generateContent"
        
        # Add API key to URL or headers
        params = {"key": self.config.api_key} if self.config.api_key else {}
        
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            }
        }
        
        delay = self.config.base_delay
        
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await self._client.post(url, json=payload, params=params)
                
                if response.status_code == 429:
                    wait_time = delay * (2 ** attempt)
                    logger.warning(f"Gemini rate limited, waiting {wait_time}s")
                    await asyncio.sleep(wait_time)
                    continue
                
                if response.status_code != 200:
                    logger.error(f"Gemini API error: {response.status_code} - {response.text}")
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(delay)
                        continue
                    raise Exception(f"Gemini API returned status {response.status_code}")
                
                result = response.json()
                candidates = result.get("candidates", [])
                if candidates and candidates[0].get("content"):
                    content = candidates[0]["content"]["parts"][0]["text"]
                    self._request_count += 1
                    return content
                else:
                    raise Exception("Unexpected Gemini response format")
                    
            except Exception as e:
                logger.error(f"Gemini request error: {e}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(delay * (2 ** attempt))
                    continue
                raise
        
        raise Exception("Max retries exceeded for Gemini request")
    
    async def analyze_code(
        self,
        code_context: str,
        rule_description: str,
    ) -> LLMAnalysisResult:
        """Analyze code using Gemini."""
        # Reuse the same prompt format as OpenAI client
        from engine.llm.client import OpenAILLMClient
        # For now, delegate to OpenAI client format
        # In a full implementation, would have Gemini-specific prompt formatting
        pass


# ─── Caching Layer ───────────────────────────────────────────────────────────

class ResponseCache:
    """In-memory / SQLite response caching for LLM calls."""
    
    def __init__(self, use_sqlite: bool = False, sqlite_path: str = "llm_cache.db"):
        self.use_sqlite = use_sqlite
        self.memory_cache: Dict[str, LLMAnalysisResult] = {}
        self.sqlite_path = sqlite_path
        
        if use_sqlite:
            import sqlite3
            self._sqlite_conn = sqlite3.connect(sqlite_path)
            self._sqlite_conn.execute("""
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    file_sha256 TEXT NOT NULL,
                    rule_id TEXT NOT NULL,
                    prompt_version TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            self._sqlite_conn.commit()
    
    def _make_key(self, file_sha256: str, rule_id: str, prompt_version: str) -> str:
        """Create cache key from components."""
        return f"{file_sha256}:{rule_id}:{prompt_version}"
    
    def get(self, file_sha256: str, rule_id: str, prompt_version: str) -> Optional[LLMAnalysisResult]:
        """Get cached LLM result."""
        key = self._make_key(file_sha256, rule_id, prompt_version)
        
        # Check memory first
        if key in self.memory_cache:
            return self.memory_cache[key]
        
        # Check SQLite if enabled
        if self.use_sqlite and self._sqlite_conn:
            cursor = self._sqlite_conn.execute(
                "SELECT result_json FROM llm_cache WHERE cache_key = ?",
                (key,),
            )
            row = cursor.fetchone()
            if row:
                result_data = json.loads(row[0])
                from engine.llm.schemas import LLMAnalysisResult
                return LLMAnalysisResult(**result_data)
        
        return None
    
    def set(
        self,
        file_sha256: str,
        rule_id: str,
        prompt_version: str,
        result: LLMAnalysisResult,
    ) -> None:
        """Cache LLM result."""
        key = self._make_key(file_sha256, rule_id, prompt_version)
        
        # Store in memory
        self.memory_cache[key] = result
        
        # Store in SQLite if enabled
        if self.use_sqlite and self._sqlite_conn:
            import sqlite3
            result_json = result.model_dump_json()
            self._sqlite_conn.execute(
                """INSERT OR REPLACE INTO llm_cache (cache_key, file_sha256, rule_id, prompt_version, result_json)
                   VALUES (?, ?, ?, ?, ?)""",
                (key, file_sha256, rule_id, prompt_version, result_json),
            )
            self._sqlite_conn.commit()
    
    def invalidate(self, file_sha256: str, rule_id: str, prompt_version: str) -> None:
        """Invalidate cached result."""
        key = self._make_key(file_sha256, rule_id, prompt_version)
        self.memory_cache.pop(key, None)
        
        if self.use_sqlite and self._sqlite_conn:
            self._sqlite_conn.execute(
                "DELETE FROM llm_cache WHERE cache_key = ?",
                (key,),
            )
            self._sqlite_conn.commit()


# ─── Factory ─────────────────────────────────────────────────────────────────

def create_llm_client(config: Optional[LLMConfig] = None) -> BaseLLMClient:
    """Factory function to create LLM client based on config."""
    if config is None:
        config = load_config()
    
    provider = config.provider.lower()
    
    if provider == "openai":
        return OpenAILLMClient(config)
    elif provider == "gemini":
        return GeminiLLMClient(config)
    elif provider == "local":
        # Could use a local gateway like Ollama, OpenRouter, etc.
        return OpenAILLMClient(config)  # OpenAI-compatible by default
    else:
        logger.warning(f"Unknown LLM provider: {provider}, defaulting to OpenAI-compatible")
        return OpenAILLMClient(config)