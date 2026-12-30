# CodePulse AI: AI-Powered Code Review & Complexity Auditor

## 📊 Overview

**CodePulse AI** is a full-stack monorepo for automated code analysis, reviewing Python and JavaScript/TypeScript repositories for cyclomatic complexity, anti-patterns, security smells, and maintainability metrics. It provides automated PR comments, trend dashboards, and integrates with GitHub Actions for continuous code quality enforcement.

### 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (Next.js 15)                      │
│  • App Router with TypeScript                                         │
│  • Tailwind CSS + Framer Motion animations                            │
│  • Recharts for trend visualization                                   │
│  • Lucide icons                                                       │
│  • Dark charcoal (#0f172a) + Metallic Gold (#D4AF37) aesthetic       │
└───────────────────────┬─────────────────────────────────────────────┘
│       GRAPHQL/REST  │                                                    │
└───────────────────────┼─────────────────────────────────────────────┘
│           │           │                                                    │
│           ▼           ▼                                                    ▼
│  ┌─────────────────┐  ┌─────────────────┐  ┌────────────────────┐      │
│  │   ENGINE (FastAPI)    │  │   DATABASE (PostgreSQL) │  │   REDIS (Job Queue) │      │
│  │  • AST Analysis   │  │  • Repository history   │  │  • Scan orchestration│      │
│  │  • LLM Integration│  │  • Scan run tracking    │  │  • Rate limiting     │      │
│  │  • SARIF export   │  │  • File metrics         │  │  • Webhook handling  │      │
│  │  • Metrics endpoint│  │  • PR audit logs        │  │                      │      │
│  └─────────────────┘  └─────────────────┘  └────────────────────┘      │
│                         │                     │                        │        │
│                         ▼                     ▼                        ▼        │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │                 GITHUB ACTIONS & WEBHOOKS                          │ │ │
│  │  • PR audit workflow (codepulse-audit.yml)                        │ │ │
│  │  • SARIF code scanning integration                                │ │ │
│  │  • Inline PR comments & summary table                             │ │ │
│  │  • Gate status enforcement                                        │ │ │
│  │  • HMAC-SHA256 webhook verification                               │ │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
```

### 🚀 Quickstart

```bash
# 1. Clone and install
git clone https://github.com/shashank216A/repolens-ai.git
cd repolens-ai

# 2. Install dependencies
cd engine && pip install -e .
cd ../web && npm install

# 3. Configure environment variables
cp .env.example .env
# Edit .env with your settings:
#   - OPENAI_API_KEY or GEMINI_API_KEY
#   - POSTGRES_PASSWORD
#   - LLM_PROVIDER (openai|gemini|local)

# 4. Initialize the database
cd engine
python -c "from engine.db__init import init_db; init_db()"

# 5. Start the services
docker-compose up -d

# 6. Access the application
#   - API:      http://localhost:8000
#   - Web UI:   http://localhost:3000
#   - Prometheus: http://localhost:9090
#   - Grafana:    http://localhost:3001 (admin/admin)

# 7. Run your first analysis
curl -X POST "http://localhost:8000/scan/repo" \
  -H "Content-Type: application/json" \
  -d '{"repo_path": "/path/to/your/repo"}'
```

### ⚙️ Configuration (.codepulse.yml)

Create a `.codepulse.yml` in your repository root to customize analysis behavior:

```yaml
# Rule configuration
max_cyclomatic_complexity: 15
max_cognitive_complexity: 20

# Security patterns
critical_security_patterns:
  - eval
  - exec
  - hardcoded_secret
  - subprocess_shell_true

# Gate enforcement
fail_on_critical: true
fail_on_high_complexity: true

# Review behavior
auto_post_comments: true
summary_comment: true

# Multi-model LLM routing
primary_model: "gpt-4o-mini"
fallback_model: "gpt-4o"
token_budget_guard: true
```

### 📦 GitHub Actions Setup

The monoreci includes GitHub Actions workflows for automated code auditing:

```yaml
# .github/workflows/codepulse-audit.yml
# Triggered on: pull_request (opened, synchronize, reopened), push to main
# Features:
#   - AST complexity delta detection (PR branch vs. base)
#   - Inline PR review comments with severity badges
#   - Sticky summary scorecard comment
#   - SARIF 2.1.0 upload for GitHub Code Scanning
#   - Automatic gate failure on Critical security smells
#   - Configurable via .codepulse.yml
```

### 🐳 Docker Services

| Service | Port | Description |
|---------|------|-------------|
| `api` | 8000 | FastAPI engine with AST analysis, LLM integration |
| `web` | 3000 | Next.js 15 dashboard with animated UI |
| `db` | 5432 | PostgreSQL 16 with persistent volume |
| `redis` | 6379 | Redis job queue for large repo scans |
| `prometheus` | 9090 | Metrics endpoint scraper |
| `grafana` | 3001 | Dashboard visualization |

### 🔧 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/scan/file` | POST | Scan single file for metrics |
| `/scan/repo` | POST | Scan entire repository |
| `/analyze/pr-diff` | POST | Analyze PR diff with LLM |
| `/analyze/llm` | POST | LLM-powered code analysis |
| `/metrics` | GET | Prometheus metrics endpoint |
| `/config/llm` | POST | Set LLM configuration |

### 📊 Monitoring & Observability

- **Prometheus metrics** at `/metrics` endpoint
  - `codepulse_scan_duration_seconds` - Scan execution time
  - `codepulse_findings_total` - Total findings by type/severity
  - `codepulse_gate_status` - Current gate Pass/Fail
  - `codepulse_llm_tokens_total` - LLM token usage
  - `codepulse_api_requests_total` - Request count by endpoint

- **Grafana dashboards** pre-configured for:
  - Scan duration trends
  - Complexity trend lines (30/90/365 days)
  - Security smell accumulation
  - Repository health leaderboard
  - Developer productivity metrics

### 🛡️ Security Features

- HMAC-SHA256 webhook signature verification (`X-Hub-Signature-256`)
- Rate limiting with token-bucket policy
- CORS lockdown to trusted domains
- Encrypted secret vault for API keys
- Audit logs for all config changes
- Multi-tenant workspace support (future)

### 📚 API Reference

Full OpenAPI specification available at `http://localhost:8000/docs`

### 🤝 Extending CodePulse AI

#### Adding Custom Rules

Create custom YAML/Rego rules via the UI at `/settings` or edit `.codepulse.yml`:

```yaml
# Custom rule example
id: "R999"
name: "My Custom Rule"
description: "Detects my specific pattern"
severity: "medium"
type: "anti-pattern"
threshold: 3
enabled: true
```

#### Plugin SDK

```python
from engine.plugin import BasePlugin

class MyCustomPlugin(BasePlugin):
    """Extend CodePulse AI with custom AST rules."""
    
    def check(self, tree: ast.AST, source: str) -> list[Finding]:
        """Run custom analysis and return findings."""
        # Your rule logic here
        pass
```

### 🙋‍♂️ Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

### 📬 Contact

- **GitHub:** [@shashank216A](https://github.com/shashank216A)
- **Project:** [repolens-ai](https://github.com/shashank216A/repolens-ai)