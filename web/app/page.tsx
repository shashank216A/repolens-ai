"use client";

import { useState, useEffect, useCallback } from "react";
import {
  Shield,
  TrendingUp,
  Activity,
  AlertCircle,
  Layout,
  CheckCircle2,
  XCircle,
  Play,
  FolderSearch,
  Code2,
  Loader2,
  Download,
  Sparkles,
  Database,
  Trash2,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { KPICard } from "./components/kpi-card";

interface Issue {
  type: string;
  message: string;
  severity: string;
  line: number;
}

interface FunctionMetric {
  name: string;
  line: number;
  cyclomatic_complexity: number;
  cognitive_complexity: number;
}

interface FileScanResult {
  scan_id?: number | null;
  file_path: string;
  complexity: {
    average_cyclomatic_complexity: number;
    average_cognitive_complexity: number;
    halstead_volume: number;
    halstead_difficulty: number;
    halstead_effort: number;
    estimated_debugging_time: number;
    functions: FunctionMetric[];
  };
  anti_patterns: Issue[];
  security_smells: Issue[];
  maintainability_index: number;
  sloc: number;
}

interface RepoScanResult {
  scan_id?: number | null;
  repository: string;
  total_files_analyzed: number;
  average_complexity: number;
  average_maintainability: number;
  total_anti_patterns: number;
  total_security_smells: number;
  files: FileScanResult[];
}

interface SavedScan {
  id: number;
  target: string;
  scan_type: string;
  total_files: number;
  avg_complexity: number;
  maintainability_index: number;
  security_smells: number;
  anti_patterns: number;
  sloc_total: number;
  created_at: string;
}

interface RefactorSuggestion {
  title: string;
  severity: string;
  line: number;
  recommendation: string;
}

interface ReviewResponse {
  mode: "llm" | "heuristic";
  llm_summary: string | null;
  suggestions: RefactorSuggestion[];
}

const DEFAULT_CODE = `def process_order(items, discount, tax_rate, user, coupon, region):
    total = 0
    for item in items:
        if item.get("active"):
            total += item["price"] * item["qty"]
    if coupon:
        total -= discount
    return total * (1 + tax_rate)
`;

export default function ExecutiveOverview() {
  const apiUrl =
    process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  const [engineStatus, setEngineStatus] = useState<
    "checking" | "healthy" | "offline"
  >("checking");
  const [dbConnected, setDbConnected] = useState<boolean>(false);
  const [mode, setMode] = useState<"repo" | "code">("repo");
  const [repoPath, setRepoPath] = useState("/app/engine");
  const [codeSnippet, setCodeSnippet] = useState(DEFAULT_CODE);
  const [filename, setFilename] = useState("snippet.py");
  const [loading, setLoading] = useState(false);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [repoResult, setRepoResult] = useState<RepoScanResult | null>(null);
  const [fileResult, setFileResult] = useState<FileScanResult | null>(null);
  const [review, setReview] = useState<ReviewResponse | null>(null);
  const [history, setHistory] = useState<SavedScan[]>([]);

  const loadHistory = useCallback(async () => {
    try {
      const res = await fetch(`${apiUrl}/scans`);
      if (res.ok) {
        const data = await res.json();
        setHistory(Array.isArray(data?.scans) ? data.scans : []);
      }
    } catch {
      // Ignore if engine is offline
    }
  }, [apiUrl]);

  useEffect(() => {
    fetch(`${apiUrl}/health`)
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((data) => {
        setEngineStatus(data?.status === "healthy" ? "healthy" : "offline");
        setDbConnected(Boolean(data?.database_connected));
        loadHistory();
      })
      .catch(() => {
        setEngineStatus("offline");
        setDbConnected(false);
      });
  }, [apiUrl, loadHistory]);

  async function runScan() {
    setLoading(true);
    setError(null);
    setReview(null);

    try {
      if (mode === "repo") {
        const res = await fetch(
          `${apiUrl}/scan/repo?repo_path=${encodeURIComponent(repoPath)}`,
          { method: "POST" }
        );
        const data = await res.json();
        if (!res.ok) throw new Error(data?.detail || "Repository scan failed.");
        setRepoResult(data);
        setFileResult(null);
      } else {
        const res = await fetch(`${apiUrl}/scan/code`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: codeSnippet, filename }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data?.detail || "Code scan failed.");
        setFileResult(data);
        setRepoResult(null);
      }
      loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scan failed.");
    } finally {
      setLoading(false);
    }
  }

  async function downloadSarif() {
    setError(null);
    try {
      const res =
        mode === "repo"
          ? await fetch(
              `${apiUrl}/scan/repo/sarif?repo_path=${encodeURIComponent(repoPath)}`,
              { method: "POST" }
            )
          : await fetch(`${apiUrl}/scan/code/sarif`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ code: codeSnippet, filename }),
            });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "SARIF export failed.");
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/sarif+json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "repolens-report.sarif";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "SARIF export failed.");
    }
  }

  async function runRefactorReview() {
    setReviewLoading(true);
    setError(null);
    try {
      const res = await fetch(`${apiUrl}/review/code`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: codeSnippet, filename }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Review failed.");
      setReview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed.");
    } finally {
      setReviewLoading(false);
    }
  }

  async function deleteHistoryItem(id: number) {
    try {
      const res = await fetch(`${apiUrl}/scans/${id}`, { method: "DELETE" });
      if (res.ok) {
        setHistory((prev) => prev.filter((item) => item.id !== id));
      }
    } catch {
      // Ignore delete error
    }
  }

  const avgComplexity = repoResult
    ? repoResult.average_complexity
    : fileResult
      ? fileResult.complexity.average_cyclomatic_complexity
      : "—";
  const maintainability = repoResult
    ? repoResult.average_maintainability
    : fileResult
      ? fileResult.maintainability_index
      : "—";
  const securityCount = repoResult
    ? repoResult.total_security_smells
    : fileResult
      ? fileResult.security_smells.length
      : "—";
  const antiPatternCount = repoResult
    ? repoResult.total_anti_patterns
    : fileResult
      ? fileResult.anti_patterns.length
      : "—";

  const chartData = repoResult
    ? repoResult.files.map((f) => ({
        name: f.file_path.split("/").slice(-1)[0],
        complexity: f.complexity.average_cyclomatic_complexity,
        maintainability: f.maintainability_index,
      }))
    : fileResult
      ? fileResult.complexity.functions.map((fn) => ({
          name: fn.name,
          complexity: fn.cyclomatic_complexity,
          cognitive: fn.cognitive_complexity,
        }))
      : [];

  const allIssues: Array<Issue & { file: string }> = repoResult
    ? repoResult.files.flatMap((f) =>
        [...f.security_smells, ...f.anti_patterns].map((issue) => ({
          ...issue,
          file: f.file_path.split("/").slice(-1)[0],
        }))
      )
    : fileResult
      ? [...fileResult.security_smells, ...fileResult.anti_patterns].map(
          (issue) => ({
            ...issue,
            file: fileResult.file_path,
          })
        )
      : [];

  return (
    <section className="py-10">
      <div className="max-w-7xl mx-auto px-4 space-y-8">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-elevated">
              Executive Overview
            </h1>
            <p className="text-sm text-muted-foreground mt-1">
              Complexity auditing, refactor advice, SARIF export, and saved
              PostgreSQL scan history.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-border bg-elevated text-xs">
              {engineStatus === "healthy" ? (
                <>
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  <span className="text-elevated">Engine API: Healthy</span>
                </>
              ) : engineStatus === "offline" ? (
                <>
                  <XCircle className="w-4 h-4 text-critical" />
                  <span className="text-muted-foreground">
                    Engine API: Offline
                  </span>
                </>
              ) : (
                <span className="text-muted-foreground">Checking API...</span>
              )}
            </div>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-border bg-elevated text-xs">
              <Database
                className={`w-4 h-4 ${
                  dbConnected ? "text-green-500" : "text-muted-foreground"
                }`}
              />
              <span className="text-elevated">
                {dbConnected ? "Postgres: Connected" : "Postgres: Disconnected"}
              </span>
            </div>
          </div>
        </div>

        {/* Live Scanner Controls */}
        <div className="rounded-xl bg-elevated border border-border p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMode("repo")}
                className={`px-3 py-1.5 rounded-lg text-sm flex items-center gap-2 border transition ${
                  mode === "repo"
                    ? "border-gold text-gold bg-charcoal"
                    : "border-border text-muted-foreground hover:text-elevated"
                }`}
              >
                <FolderSearch className="w-4 h-4" />
                Scan Repository
              </button>
              <button
                type="button"
                onClick={() => setMode("code")}
                className={`px-3 py-1.5 rounded-lg text-sm flex items-center gap-2 border transition ${
                  mode === "code"
                    ? "border-gold text-gold bg-charcoal"
                    : "border-border text-muted-foreground hover:text-elevated"
                }`}
              >
                <Code2 className="w-4 h-4" />
                Paste Python Code
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {mode === "code" && (
                <button
                  type="button"
                  onClick={runRefactorReview}
                  disabled={reviewLoading || engineStatus === "offline"}
                  className="px-3 py-2 rounded-lg border border-purple text-purple text-sm flex items-center gap-2 hover:bg-purple/10 disabled:opacity-50"
                >
                  {reviewLoading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  Refactor Advice
                </button>
              )}
              <button
                type="button"
                onClick={downloadSarif}
                disabled={engineStatus === "offline"}
                className="px-3 py-2 rounded-lg border border-border text-elevated text-sm flex items-center gap-2 hover:border-gold hover:text-gold disabled:opacity-50"
              >
                <Download className="w-4 h-4" />
                Download SARIF
              </button>
              <button
                type="button"
                onClick={runScan}
                disabled={loading || engineStatus === "offline"}
                className="px-4 py-2 rounded-lg bg-gold text-charcoal font-semibold text-sm flex items-center gap-2 hover:opacity-90 disabled:opacity-50"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Play className="w-4 h-4" />
                )}
                {loading ? "Scanning..." : "Run Live Scan"}
              </button>
            </div>
          </div>

          {mode === "repo" ? (
            <div className="space-y-1.5">
              <label className="text-xs text-muted-foreground">
                Container directory path (default mounted path is{" "}
                <code className="text-gold">/app/engine</code>)
              </label>
              <input
                type="text"
                value={repoPath}
                onChange={(e) => setRepoPath(e.target.value)}
                className="w-full rounded-lg bg-charcoal border border-border px-3 py-2 text-sm text-elevated focus:outline-none focus:border-gold"
                placeholder="/app/engine"
              />
            </div>
          ) : (
            <div className="space-y-2">
              <input
                type="text"
                value={filename}
                onChange={(e) => setFilename(e.target.value)}
                className="w-64 rounded-lg bg-charcoal border border-border px-3 py-1.5 text-xs text-elevated focus:outline-none focus:border-gold"
                placeholder="snippet.py"
              />
              <textarea
                value={codeSnippet}
                onChange={(e) => setCodeSnippet(e.target.value)}
                rows={8}
                className="w-full rounded-lg bg-charcoal border border-border p-3 font-mono text-xs text-elevated focus:outline-none focus:border-gold"
              />
            </div>
          )}

          {error && (
            <p className="text-sm text-critical bg-charcoal border border-critical/40 rounded-lg px-3 py-2">
              {error}
            </p>
          )}
        </div>

        {/* Refactor Advice Panel */}
        {review && (
          <div className="rounded-xl bg-elevated border border-purple/40 p-6 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-semibold text-elevated flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-purple" />
                Refactor Advice
              </h2>
              <span className="text-xs px-2.5 py-1 rounded-full bg-charcoal border border-border text-muted-foreground">
                Mode: {review.mode === "llm" ? "OpenAI LLM" : "AST Heuristics"}
              </span>
            </div>
            {review.llm_summary && (
              <p className="text-sm text-elevated whitespace-pre-wrap bg-charcoal rounded-lg p-3 border border-border">
                {review.llm_summary}
              </p>
            )}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {review.suggestions.map((s, idx) => (
                <div
                  key={`${s.title}-${idx}`}
                  className="rounded-lg bg-charcoal border border-border p-4 space-y-1"
                >
                  <p className="text-xs font-semibold text-gold">{s.title}</p>
                  <p className="text-xs text-elevated">{s.recommendation}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* KPI Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <KPICard
            title="Avg Complexity"
            value={avgComplexity}
            subtitle={
              repoResult
                ? `${repoResult.total_files_analyzed} files scanned`
                : fileResult
                  ? `${fileResult.complexity.functions.length} functions`
                  : "Run a scan to populate"
            }
            icon={Activity}
            color="gold"
          />
          <KPICard
            title="Maintainability"
            value={maintainability}
            subtitle="Radon MI score (0–100)"
            icon={TrendingUp}
            color="purple"
          />
          <KPICard
            title="Security Smells"
            value={securityCount}
            subtitle="Critical findings"
            icon={Shield}
            color={Number(securityCount) > 0 ? "critical" : "gold"}
          />
          <KPICard
            title="Anti-Patterns"
            value={antiPatternCount}
            subtitle="Warnings & errors"
            icon={AlertCircle}
            color={Number(antiPatternCount) > 0 ? "critical" : "gold"}
          />
        </div>

        {/* Charts */}
        {chartData.length > 0 && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-xl bg-elevated border border-border p-6">
              <h2 className="text-lg font-semibold text-elevated mb-4 flex items-center gap-2">
                <Activity className="w-5 h-5 text-gold" />
                {repoResult
                  ? "Complexity by File"
                  : "Cyclomatic Complexity by Function"}
              </h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#262626" />
                    <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                    <YAxis stroke="#64748b" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#141414",
                        border: "1px solid #262626",
                        color: "#f1f5f9",
                      }}
                    />
                    <Bar
                      dataKey="complexity"
                      fill="#D4AF37"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl bg-elevated border border-border p-6">
              <h2 className="text-lg font-semibold text-elevated mb-4 flex items-center gap-2">
                <Layout className="w-5 h-5 text-purple" />
                {repoResult
                  ? "Maintainability Index by File"
                  : "Cognitive Complexity by Function"}
              </h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#262626" />
                    <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                    <YAxis stroke="#64748b" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#141414",
                        border: "1px solid #262626",
                        color: "#f1f5f9",
                      }}
                    />
                    <Bar
                      dataKey={repoResult ? "maintainability" : "cognitive"}
                      fill="#A855F7"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* Findings Table */}
        {(repoResult || fileResult) && (
          <div className="rounded-xl bg-elevated border border-border p-6">
            <h2 className="text-lg font-semibold text-elevated mb-4">
              Findings ({allIssues.length})
            </h2>
            {allIssues.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No security smells or anti-patterns detected.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead>
                    <tr className="border-b border-border text-muted-foreground">
                      <th className="py-2 pr-4">File</th>
                      <th className="py-2 pr-4">Severity</th>
                      <th className="py-2 pr-4">Type</th>
                      <th className="py-2 pr-4">Line</th>
                      <th className="py-2">Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {allIssues.map((issue, idx) => (
                      <tr
                        key={`${issue.file}-${issue.type}-${idx}`}
                        className="border-b border-border/50"
                      >
                        <td className="py-2 pr-4 font-mono text-xs text-elevated">
                          {issue.file}
                        </td>
                        <td
                          className={`py-2 pr-4 text-xs font-semibold uppercase ${
                            issue.severity === "critical" ||
                            issue.severity === "error"
                              ? "text-critical"
                              : "text-gold"
                          }`}
                        >
                          {issue.severity}
                        </td>
                        <td className="py-2 pr-4 text-xs text-muted-foreground">
                          {issue.type}
                        </td>
                        <td className="py-2 pr-4 text-xs text-muted-foreground">
                          {issue.line > 0 ? issue.line : "—"}
                        </td>
                        <td className="py-2 text-xs text-elevated">
                          {issue.message}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Persistent Scan History */}
        <div className="rounded-xl bg-elevated border border-border p-6">
          <h2 className="text-lg font-semibold text-elevated mb-4 flex items-center gap-2">
            <Database className="w-5 h-5 text-gold" />
            Saved Scan History ({history.length})
          </h2>
          {history.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No saved scans yet. Run a scan above to persist results to
              PostgreSQL.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="border-b border-border text-muted-foreground">
                    <th className="py-2 pr-4">Target</th>
                    <th className="py-2 pr-4">Type</th>
                    <th className="py-2 pr-4">Files</th>
                    <th className="py-2 pr-4">Avg CC</th>
                    <th className="py-2 pr-4">MI</th>
                    <th className="py-2 pr-4">Security</th>
                    <th className="py-2 pr-4">Anti-Patterns</th>
                    <th className="py-2 pr-4">Timestamp</th>
                    <th className="py-2"></th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((run) => (
                    <tr key={run.id} className="border-b border-border/50">
                      <td className="py-2 pr-4 font-mono text-xs text-elevated">
                        {run.target}
                      </td>
                      <td className="py-2 pr-4 text-xs text-muted-foreground uppercase">
                        {run.scan_type}
                      </td>
                      <td className="py-2 pr-4 text-xs text-elevated">
                        {run.total_files}
                      </td>
                      <td className="py-2 pr-4 text-xs text-gold">
                        {run.avg_complexity}
                      </td>
                      <td className="py-2 pr-4 text-xs text-purple">
                        {run.maintainability_index}
                      </td>
                      <td className="py-2 pr-4 text-xs text-elevated">
                        {run.security_smells}
                      </td>
                      <td className="py-2 pr-4 text-xs text-elevated">
                        {run.anti_patterns}
                      </td>
                      <td className="py-2 pr-4 text-xs text-muted-foreground">
                        {new Date(run.created_at).toLocaleString()}
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() => deleteHistoryItem(run.id)}
                          className="text-muted-foreground hover:text-critical"
                          title="Delete scan"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
