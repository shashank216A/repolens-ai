"use client";

import { useState, useEffect } from "react";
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
  repository: string;
  total_files_analyzed: number;
  average_complexity: number;
  average_maintainability: number;
  total_anti_patterns: number;
  total_security_smells: number;
  files: FileScanResult[];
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
  const [mode, setMode] = useState<"repo" | "code">("repo");
  const [repoPath, setRepoPath] = useState("/app/engine");
  const [codeSnippet, setCodeSnippet] = useState(DEFAULT_CODE);
  const [filename, setFilename] = useState("snippet.py");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [repoResult, setRepoResult] = useState<RepoScanResult | null>(null);
  const [fileResult, setFileResult] = useState<FileScanResult | null>(null);

  useEffect(() => {
    fetch(`${apiUrl}/health`)
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((data) => {
        setEngineStatus(data?.status === "healthy" ? "healthy" : "offline");
      })
      .catch(() => setEngineStatus("offline"));
  }, [apiUrl]);

  async function runScan() {
    setLoading(true);
    setError(null);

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
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scan failed.");
    } finally {
      setLoading(false);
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
              Run live complexity, maintainability, and security scans via the
              FastAPI engine.
            </p>
          </div>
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
                  Engine API: Unreachable
                </span>
              </>
            ) : (
              <span className="text-muted-foreground">
                Checking Engine API...
              </span>
            )}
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
      </div>
    </section>
  );
}
