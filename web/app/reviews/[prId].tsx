"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence, useAnimation, Variants } from "framer-motion";
import { Shield, TrendingUp, Layout, Settings, Search, Zap, Folder, File as FileIcon, BarChart3, Activity, Award, AlertCircle, Eye, Loop, MessageCircle, Code, Mouse, Palette } from "lucide-react";
import { KPICard } from "@/components/kpi-card";

interface PRReview {
  id: string;
  number: number;
  repo: string;
  title: string;
  status: "open" | "closed" | "merged";
  complexityDelta: number;
  securityCount: number;
  antiPatternCount: number;
  maintainabilityIndex: number;
  gateStatus: "pass" | "fail";
  createdAt: string;
  updatedAt: string;
}

interface AIComment {
  id: string;
  severity: "critical" | "high" | "medium" | "low";
  type: string;
  message: string;
  line: number;
  suggestedFix: string;
  expanded: boolean;
}

export default function PRReviews() {
  const [repos, setRepos] = useState<PRReview[]>([]);
  const [selectedPR, setSelectedPR] = useState<PRReview | null>(null);
  const [reduced, setReduced] = useState(false);
  const animation = useAnimation();
  const kpiAnimation = useAnimation();

  // Check reduced motion preference
  useEffect(() => {
    const mql = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mql.matches);
    const listener = () => setReduced(mql.matches);
    mql.addEventListener("change", listener);
    return () => mql.removeEventListener("change", listener);
  }, []);

  // Mock data
  useEffect(() => {
    const mockPRs: PRReview[] = [
      {
        id: "1",
        number: 142,
        repo: "monorepo-platform",
        title: "Refactor user service authentication",
        status: "open",
        complexityDelta: 3,
        securityCount: 0,
        antiPatternCount: 2,
        maintainabilityIndex: 71,
        gateStatus: "pass",
        createdAt: "2026-12-15",
        updatedAt: "2026-12-28",
      },
      {
        id: "2",
        number: 143,
        repo: "api-service",
        title: "Fix security vulnerabilities in data layer",
        status: "open",
        complexityDelta: 0,
        securityCount: 1,
        antiPatternCount: 0,
        maintainabilityIndex: 45,
        gateStatus: "fail",
        createdAt: "2026-12-20",
        updatedAt: "2026-12-28",
      },
      {
        id: "3",
        number: 144,
        repo: "web-app",
        title: "Update dependency versions",
        status: "merged",
        complexityDelta: -2,
        securityCount: 0,
        antiPatternCount: 1,
        maintainabilityIndex: 89,
        gateStatus: "pass",
        createdAt: "2026-12-10",
        updatedAt: "2026-12-20",
      },
    ];

    setRepos(mockPRs);
  }, []);

  const cardVariants: Variants = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -20 },
  };

  const prismVariant = {
    hidden: { boxShadow: "0 0 0 0 rgba(212, 175, 55, 0)" },
    visible: { boxShadow: "0 0 20px rgba(212, 175, 55, 0.4)" },
    transition: { type: "spring", stiffness: 150, damping: 20 },
  };

  return (
    <section className="py-12">
      <div className="max-w-7xl mx-auto px-4">
        
        {/* PR List with staggered entrance */}
        <motion.div
          animate={animation}
          className="space-y-4 reduce-motion"
        >
          {repos.map((pr) => (
            <motion.div
              key={pr.id}
              variants={cardVariants}
              initial="hidden"
              animate="visible"
              className="rounded-xl bg-elevated border border-border p-6 hover:bg-gold/5 transition-colors cursor-pointer group"
              onClick={() => setSelectedPR(pr)}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <h3 className="text-lg font-medium text-elevated">
                    #{pr.number} {pr.title}
                  </h3>
                  <p className="text-sm text-muted-foreground mt-1">
                    {pr.repo} • {pr.createdAt.slice(0, 10)}
                  </p>
                </div>
                
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-1 rounded text-xs font-medium ${
                      pr.gateStatus === "fail" ? "bg-critical text-white" : "bg-gold/10 text-gold"}
                    `}
                  >
                    {pr.gateStatus === "fail" ? "FAIL" : "PASS"}
                  </span>
                </div>
              </div>
              
              {/* Metric badges */}
              <div className="mt-3 flex flex-wrap gap-2">
                <span
                  className={`px-2 py-1 text-xs rounded ${
                    pr.complexityDelta > 0 ? "bg-red-100/20 text-red-300" : "bg-gold/10 text-gold"}
                  `}
                >
                  Complexity: {pr.complexityDelta > 0 ? `+${pr.complexityDelta}` : pr.complexityDelta}
                </span>
                <span
                  className={`px-2 py-1 text-xs rounded ${
                    pr.securityCount > 0 ? "bg-critical/20 text-critical" : "bg-gold/10 text-gold"}
                  `}
                >
                  Security: {pr.securityCount}
                </span>
                <span
                  className={`px-2 py-1 text-xs rounded ${
                    pr.antiPatternCount > 0 ? "bg-amber/20 text-amber-300" : "bg-gold/10 text-gold"}
                  `}
                >
                  Anti-patterns: {pr.antiPatternCount}
                </span>
                <span
                  className={`px-2 py-1 text-xs rounded ${
                    pr.maintainabilityIndex < 60 ? "bg-critical/20 text-critical" : "bg-gold/10 text-gold"}
                  `}
                >
                  MI: {pr.maintainabilityIndex}
                </span>
              </div>
            </motion.div>
          ))}
        </motion.div>

        {/* Selected PR Detail View */}
        {selectedPR && (
          <motion.div
            animate={animation}
            className="mt-8 rounded-xl bg-elevated border border-border p-8 reduce-motion"
          >
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-2xl font-semibold text-elevated">
                  PR #{selectedPR.number} {selectedPR.title}
                </h2>
                <p className="text-muted-foreground mt-1">
                  {selectedPR.repo} • {selectedPR.updatedAt.slice(0, 10)}
                </p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <span
                    className={`px-2 py-1 rounded text-xs font-medium ${
                      selectedPR.gateStatus === "fail" ? "bg-critical text-white" : "bg-gold/10 text-gold"}
                    `}
                  >
                    Gate: {selectedPR.gateStatus === "fail" ? "❌ FAIL" : "✅ PASS"}
                  </span>
                  <span
                    className={`px-2 py-1 rounded text-xs ${
                      selectedPR.complexityDelta > 0 ? "bg-red-100/20" : "bg-gold/10"}
                    `}
                  >
                    Complexity Δ: {selectedPR.complexityDelta > 0 ? `+${selectedPR.complexityDelta}` : selectedPR.complexityDelta}
                  </span>
                </div>
              </div>
              
              {/* Status badge */}
              <div className="flex items-center gap-2">
                <span
                  className={`px-3 py-1 rounded text-xs font-medium ${
                    selectedPR.gateStatus === "fail" ? "bg-critical text-white text-sm" : "bg-green-100 text-green-600 text-sm"}
                  `}
                >
                  {selectedPR.status}
                </span>
              </div>
            </div>

            {/* AI Comments Section */}
            <div className="mt-6 space-y-4">
              <h3 className="text-lg font-semibold text-elevated mb-4">
                <AlertCircle className="mr-2" /> AI Review Comments
              </h3>
              
              {/* Generate some sample comments based on PR data */}
              <div className="space-y-3">
                {/* Security comment if there are security issues */}
                {selectedPR.securityCount > 0 && (
                  <motion.div
                    variants={prismVariant}
                    className="rounded-xl bg-critical/10 border border-critical/20 p-5 reduce-motion"
                    animate={prismVariant.visible}
                  >
                    <div className="flex items-start">
                      <Shield className="w-5 h-5 shrink-0 text-critical mt-1" />
                      <div className="flex-1 ml-3">
                        <p className="font-medium text-critical">
                          Critical security smell detected
                        </p>
                        <p className="text-sm text-critical/80">
                          {generateSecurityComment(selectedPR)}
                        </p>
                      </div>
                    </div>
                  </motion.div>
                )}

                {/* Anti-pattern comments */}
                {selectedPR.antiPatternCount > 0 && (
                  <motion.div
                    variants={prismVariant}
                    className="rounded-xl bg-gold/10 border border-gold/20 p-5 reduce-motion"
                    animate={prismVariant.visible}
                  >
                    <div className="flex items-start">
                      <Folder className="w-5 h-5 shrink-0 text-gold mt-1" />
                      <div className="flex-1 ml-3">
                        <p className="font-medium text-gold">
                          Anti-patterns found
                        </p>
                        <p className="text-sm text-gold/80">
                          {generateAntiPatternComment(selectedPR)}
                        </p>
                      </div>
                    </div>
                  </motion.div>
                )}

                {/* Complexity comment */}
                {selectedPR.complexityDelta !== 0 && (
                  <motion.div
                    variants={prismVariant}
                    className="rounded-xl bg-purple/10 border border-purple/20 p-5 reduce-motion"
                    animate={prismVariant.visible}
                  >
                    <div className="flex items-start">
                      <Zap className="w-5 h-5 shrink-0 text-purple mt-1" />
                      <div className="flex-1 ml-3">
                        <p className="font-medium text-purple">
                          Complexity delta: {selectedPR.complexityDelta > 0 ? `+${selectedPR.complexityDelta}` : selectedPR.complexityDelta}
                        </p>
                        <p className="text-sm text-purple/80">
                          {generateComplexityComment(selectedPR)}
                        </p>
                      </div>
                    </div>
                  </motion.div>
                )}

                {/* Maintainability comment */}
                <motion.div
                  variants={prismVariant}
                  className="rounded-xl bg-gold/10 border border-gold/20 p-5 reduce-motion"
                  animate={prismVariant.visible}
                >
                  <div className="flex items-start">
                    <Star className="w-5 h-5 shrink-0 text-gold mt-1" />
                    <div className="flex-1 ml-3">
                      <p className="font-medium text-gold">
                        Maintainability Index: {selectedPR.maintainabilityIndex}
                      </p>
                      <p className="text-sm text-gold/80">
                        {generateMaintainabilityComment(selectedPR)}
                      </p>
                    </div>
                  </div>
                </motion.div>
              </div>
            </div>
          </motion.div>
        )}

        {/* New PR Card */}
        <motion.div
          animate={animation}
          className="mt-6 rounded-xl bg-elevated border border-border p-6 reduce-motion"
        >
          <h3 className="text-lg font-semibold text-elevated mb-4">
            <Plus className="mr-2" /> Create New PR Review
          </h3>
          <p className="text-muted-foreground">
            Connect your GitHub account to start auditing repositories
          </p>
        </motion.div>

      </div>
    </section>
  );
}

// Helper comment generators
function generateSecurityComment(pr: PRReview): string {
  const comments = [
    "Consider using environment variables for API keys",
    "Add input validation for database queries",
    "Review OAuth token scopes for least privilege",
    "Evaluate encryption strategy for sensitive data",
  ];
  return comments[Math.floor(Math.random() * comments.length)];
}

function generateAntiPatternComment(pr: PRReview): string {
  const comments = [
    "Extract this function to reduce complexity",
    "Consider early returns to flatten nesting",
    "Review parameter list - exceeds 5 parameters",
    "Add type annotations for better maintainability",
  ];
  return comments[Math.floor(Math.random() * comments.length)];
}

function generateComplexityComment(pr: PRReview): string {
  const comments = [
    "Add guard clauses at function entry points",
    "Consider strategy pattern for conditional logic",
    "Extract method to reduce cyclomatic complexity",
    "Review loop nesting depth - >3 levels",
  ];
  return comments[Math.floor(Math.random() * comments.length)];
}

function generateMaintainabilityComment(pr: PRReview): string {
  const comments = [
    "Add JSDoc documentation for public API",
    "Consider adding unit tests for this module",
    "Refactor to reduce cognitive complexity",
    "Add type hints for better IDE support",
  ];
  return comments[Math.floor(Math.random() * comments.length)];
}