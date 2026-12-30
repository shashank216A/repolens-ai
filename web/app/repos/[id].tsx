"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence, useAnimation, Variants } from "framer-motion";
import { FileText, Shield, TrendingUp, Layout, Settings, Search, Zap, Folder, File as FileIcon, BarChart3, Activity, Award, AlertCircle, Eye, Loop } from "lucide-react";
import { KPICard } from "@/components/kpi-card";
import { ResponsiveContainer, BarChart as RechartsBarChart, Bar, Tooltip } from "recharts";

interface FileComplexity {
  path: string;
  sloc: number;
  complexity: number;
  maintainability: number;
  severity: "low" | "medium" | "high" | "critical";
}

interface RepoTreeNode {
  label: string;
  children?: RepoTreeNode[];
  file?: FileComplexity;
  expanded?: boolean;
}

export default function RepositoryExplorer() {
  const [repos, setRepos] = useState<RepoTreeNode[]>([]);
  const [selectedNode, setSelectedNode] = useState<RepoTreeNode | null>(null);
  const [filter, setFilter] = useState<"all" | "high" | "medium" | "low">("all");
  const reduced = useReducedMotion();
  const animation = useAnimation();
  const kpiAnimation = useAnimation();

  // Mock data - replace with real API
  useEffect(() => {
    const mockRepos: RepoTreeNode[] = [
      {
        label: "monorepo-platform",
        expanded: true,
        children: [
          {
            label: "packages/api",
            expanded: true,
            children: [
              { label: "src/routes.ts", file: { path: "packages/api/src/routes.ts", sloc: 245, complexity: 7, maintainability: 85, severity: "low" } },
              { label: "src/services.ts", file: { path: "packages/api/src/services.ts", sloc: 189, complexity: 12, maintainability: 68, severity: "medium" } },
            ],
          },
          {
            label: "packages/web",
            expanded: true,
            children: [
              { label: "src/components/Header.tsx", file: { path: "packages/web/src/components/Header.tsx", sloc: 89, complexity: 5, maintainability: 92, severity: "low" } },
              { label: "src/pages/index.tsx", file: { path: "packages/web/src/pages/index.tsx", sloc: 342, complexity: 15, maintainability: 71, severity: "high" } },
            ],
          },
          {
            label: "packages/shared",
            expanded: true,
            children: [
              { label: "types/schema.ts", file: { path: "packages/shared/types/schema.ts", sloc: 156, complexity: 4, maintainability: 95, severity: "low" } },
            ],
          },
        ],
      },
      {
        label: "api-service",
        expanded: true,
        children: [
          {
            label: "src",
            expanded: true,
            children: [
              { label: "app.py", file: { path: "api-service/src/app.py", sloc: 489, complexity: 23, maintainability: 38, severity: "critical" } },
              { label: "models.py", file: { path: "api-service/src/models.py", sloc: 312, complexity: 18, maintainability: 52, severity: "high" } },
              { label: "routes.py", file: { path: "api-service/src/routes.py", sloc: 221, complexity: 9, maintainability: 76, severity: "medium" } },
            ],
          },
        ],
      },
    ];

    setRepos(mockRepos);
  }, []);
  
  // Calculate aggregated metrics
  const totalFiles = repos.reduce((sum, repo) => 
    countFiles(repo) + sum, 0);
  
  const avgComplexity = repos.flatMap(r => flatComplexity(r)).reduce((a, b) => a + b, 0) / Math.max(1, totalFiles);
  const securityCount = repos.flatMap(r => flatSeverityCritical(r)).length;
  const maintainabilityAvg = ((100 - avgComplexity * 2) || 0).toFixed(1);

  // Card entrance variants
  const cardVariants: Variants = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -20 },
  };

  const treeItemVariants: Variants = {
    hidden: { x: -20, opacity: 0 },
    visible: { x: 0, opacity: 1 },
    transition: { type: "spring", stiffness: 120, damping: 20 },
  };

  return (
    <section className="py-12">
      <div className="max-w-7xl mx-auto px-4">
        
        {/* Filter Controls */}
        <div className="mb-6 reduce-motion">
          <div className="flex gap-2">
            <button
              onClick={() => setFilter("all")}
              className={`px-3 py-1 rounded text-sm transition-colors ${
                filter === "all" ? "bg-gold text-charcoal" : "text-elevated hover:bg-gold/20"}
              `}
            >
              All
            </button>
            <button
              onClick={() => setFilter("high")}
              className={`px-3 py-1 rounded text-sm transition-colors ${
                filter === "high" ? "bg-critical text-white" : "text-elevated hover:bg-critical/20"}
              `}
            >
              Critical
            </button>
            <button
              onClick={() => setFilter("medium")}
              className={`px-3 py-1 rounded text-sm transition-colors ${
                filter === "medium" ? "bg-gold/20 text-gold" : "text-elevated hover:bg-gold/20"}
              `}
            >
              High
            </button>
            <button
              onClick={() => setFilter("low")}
              className={`px-3 py-1 rounded text-sm transition-colors ${
                filter === "low" ? "bg-elevated text-elevated" : "text-elevated hover:bg-elevated/20"}
              `}
            >
              Low
            </button>
          </div>
        </div>

        {/* Treemap/Heatmap */}
        <motion.div
          animate={animation}
          className="rounded-xl bg-elevated border border-border p-6 reduce-motion"
        >
          <h2 className="text-lg font-semibold text-elevated mb-4">
            <Folder className="mr-2" /> File Complexity Treemap
          </h2>
          
          <motion.div animate={animation} className="h-96">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={repos} margin={{ top: 20, right: 5, left: 5, bottom: 20 }}>
                <XAxis dataKey="label" stroke={goldLight} fontSize={12} />
                <YAxis domain={[0, 100]} stroke={goldLight} fontSize={12} />
                
                <CartesianGrid 
                  strokeDasharray="3 3" 
                  stroke={goldDark} 
                  strokeWidth={1}
                />
                
                <Tooltip
                  contentStyle={{ background: "elevated", color: "gold" }}
                  itemStyle={{ stroke: "gold" }}
                />
                
                {repos.map((repo, ri) => (
                  <reactive-bar
                    key={ri}
                    dataKey={repo.label}
                    fill={getFillColor(repo)}
                    stroke={goldDark}
                  />
                ))}
                
                <Legend verticalAlign="bottom" height={36} />
              </BarChart>
            </ResponsiveContainer>
          </motion.div>
        </motion.div>

        {/* File Details & Metrics */}
        <motion.div
          animate={selectedNode ? animation : undefined}
          className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8 reduce-motion"
        >
          {/* Summary Metrics */}
          <motion.div
            variants={cardVariants}
            initial="hidden"
            animate="visible"
            transition={staggerChildrenVariants}
            className="rounded-xl bg-elevated border border-border p-6"
          >
            <h3 className="text-lg font-semibold text-elevated mb-4">
              <Eye className="mr-2" /> Code Quality Summary
            </h3>
            
            <div className="grid grid-cols-2 gap-4">
              <motion.div
                animate={kpiAnimation}
                className="reduce-motion"
                style={{ animationDelay: 100 }}
              >
                <div className="text-3xl font-bold text-gold">{Math.round(avgComplexity)}</div>
                <div className="text-sm text-muted-foreground">Avg Complexity</div>
              </div>
              
              <motion.div
                animate={kpiAnimation}
                className="reduce-motion"
                style={{ animationDelay: 200 }}
              >
                <div className="text-3xl font-bold text-purple">{securityCount}</div>
                <div className="text-sm text-muted-foreground">Critical Issues</div>
              </div>
              
              <motion.div
                animate={kpiAnimation}
                className="reduce-motion"
                style={{ animationDelay: 300 }}
              >
                <div className="text-3xl font-bold text-gold">{maintainabilityAvg}%</div>
                <div className="text-sm text-muted-foreground">Maintainability</div>
              </div>
              
              <motion.div
                animate={kpiAnimation}
                className="reduce-motion"
                style={{ animationDelay: 400 }}
              >
                <div className="text-3xl font-bold text-purple">{totalFiles}</div>
                <div className="text-sm text-muted-foreground">Total Files</div>
              </div>
            </div>
          </motion.div>

          {/* Severity Distribution */}
          <motion.div
            variants={cardVariants}
            initial="hidden"
            animate="visible"
            transition={staggerChildrenVariants}
            className="rounded-xl bg-elevated border border-border p-6 reduce-motion"
            style={{ animationDelay: 100 }}
          >
            <h3 className="text-lg font-semibold text-elevated mb-4">
              <AlertCircle className="mr-2" /> Severity Distribution
            </h3>
            
            <div className="space-y-3">
              {["critical", "high", "medium", "low"].map((sev) => {
                const count = countSeverity(repos, sev);
                const Color = sev === "critical" ? "critical" : sev === "high" ? "purple" : sev === "medium" ? "gold" : "elevated";
                
                return (
                  <div key={sev} className="flex items-center justify-between">
                    <span className={Color}>{sev.charAt(0).toUpperCase() + sev.slice(1)}</span>
                    <span className="text-sm text-muted-foreground">{count}</span>
                  </div>
                );
              })}
            </div>
          </motion.div>
        </motion.div>

      </div>
    </section>
  );
}

// Helper functions
function countFiles(node: RepoTreeNode): number {
  if (node.file) return 1;
  if (node.children) return node.children.reduce((sum, child) => sum + countFiles(child), 0);
  return 0;
}

function flatComplexity(node: RepoTreeNode): number[] {
  const results: number[] = [];
  if (node.file) results.push(node.file.complexity);
  if (node.children) node.children.forEach(child => results.push(...flatComplexity(child)));
  return results;
}

function countSeverity(nodes: RepoTreeNode[], sev: string): number {
  let count = 0;
  nodes.forEach(node => {
    if (node.file && node.file.severity === sev) count++;
    if (node.children) count += countSeverity(node.children, sev);
  });
  return count;
}

function flatSeverityCritical(nodes: RepoTreeNode[]): RepoTreeNode["file"][] {
  const results: RepoTreeNode["file"][] = [];
  nodes.forEach(node => {
    if (node.file && node.file.severity === "critical") results.push(node.file);
    if (node.children) results.push(...flatSeverityCritical(node.children));
  });
  return results;
}

function getFillColor(node: RepoTreeNode): string {
  if (!node.file) return goldLight;
  if (node.file.severity === "critical") return "rgba(220, 38, 38, 0.8)";
  if (node.file.severity === "high") return "rgba(236, 72, 153, 0.8)";
  if (node.file.severity === "medium") return "rgba(239, 166, 26, 0.8)";
  return "rgba(34, 197, 94, 0.8)";
}

function reactiveBar({ dataKey, fill, stroke }: { dataKey: string; fill: string; stroke: string }) {
  // This is a simplified bar chart item - in production use Recharts Bar component properly
  return null; // Placeholder
}