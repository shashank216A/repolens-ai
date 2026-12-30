"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence, useAnimation, Variants } from "framer-motion";
import { Shield, TrendingUp, Layout, Settings, Search, Zap, Folder, File as FileIcon, BarChart3, Activity, Award, AlertCircle, Eye, Loop, MessageCircle, Code, Mouse, Palette } from "lucide-react";
import { KPICard } from "@/components/kpi-card";

export default function RuleStudio() {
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

  // Mock rules data
  const [rules, setRules] = useState<RuleConfig[]>(() => {
    const mockRules: RuleConfig[] = [
      {
        id: "R101",
        name: "Cyclomatic Complexity",
        description: "Flag functions with high cyclomatic complexity",
        severity: "high",
        threshold: 15,
        enabled: true,
        type: "complexity",
      },
      {
        id: "R102",
        name: "Long Parameter List",
        description: "Flag functions with more than 5 parameters",
        severity: "medium",
        threshold: 5,
        enabled: true,
        type: "anti-pattern",
      },
      {
        id: "R103",
        name: "Hardcoded Secrets",
        description: "Detect API keys, passwords, and tokens in code",
        severity: "critical",
        threshold: 0,
        enabled: true,
        type: "security",
      },
      {
        id: "R110",
        name: "Deep Nesting",
        description: "Flag code with nesting depth > 3",
        severity: "high",
        threshold: 3,
        enabled: false,
        type: "anti-pattern",
      },
      {
        id: "R201",
        name: "Import Detection",
        description: "Flag excessive imports and unused dependencies",
        severity: "medium",
        threshold: 10,
        enabled: true,
        type: "import",
      },
    ];
    setRules(mockRules);
    return mockRules;
  });

  const cardVariants: Variants = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -20 },
  };

  const ruleVariant = {
    hidden: { x: -20, opacity: 0 },
    visible: { x: 0, opacity: 1 },
    transition: { type: "spring", stiffness: 120, damping: 20 },
  };

  const toggleVariant = {
    hidden: { scale: 0, opacity: 0 },
    visible: { scale: 1, opacity: 1 },
    transition: { type: "spring", stiffness: 150, damping: 15 },
  };

  return (
    <section className="py-12">
      <div className="max-w-7xl mx-auto px-4">
        
        {/* Studio Header */}
        <motion.h1
          variants={cardVariants}
          initial="hidden"
          animate={animation}
          className="text-3xl font-bold text-elevated mb-6"
        >
          <Settings className="mr-2" /> Rule & Threshold Studio
        </h1>

        {/* Rules Configurator */}
        <motion.div
          animate={animation}
          className="grid grid-cols-1 lg:grid-cols-2 gap-6 reduce-motion"
        >
          {rules.map((rule) => (
            <motion.div
              key={rule.id}
              variants={ruleVariant}
              className="rounded-xl bg-elevated border border-border p-5 group"
              style={{ animationDelay: rules.indexOf(rule) * 50 }}
            >
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="text-lg font-medium text-elevated">
                    {rule.name} {rule.enabled ? "" : " (disabled)"}
                  </h3>
                  <p className="text-sm text-muted-foreground line-clamp-2">
                    {rule.description}
                  </p>
                </div>
                
                {/* Severity badge */}
                <span
                  className={`px-2 py-1 rounded text-xs font-medium ${
                    rule.severity === "critical" ? "bg-critical text-white" :
                    rule.severity === "high" ? "bg-purple text-white" :
                    rule.severity === "medium" ? "bg-gold text-charcoal" :
                    "bg-green-100 text-green-600"}
                  `}
                >
                  {rule.severity}
                </span>
              </div>

              {/* Threshold input */}
              <div className="mt-3 flex gap-3">
                <label className="text-sm text-elevated">Threshold</label>
                
                <div className="flex-1">
                  <input
                    type="number"
                    value={rule.threshold}
                    onChange={(e) => {
                      // Handle threshold change
                    }}
                    className="w-full rounded border border-border px-3 py-2 text-sm focus:outline-none focus:border-gold"
                  />
                </div>

                <button
                  onClick={() => toggleRule(rule.id)}
                  className="px-3 py-2 rounded text-sm transition-colors ${
                    rule.enabled ? "bg-gold/20 text-gold hover:bg-gold" : "bg-gold text-gold hover:bg-gold/20"
                  }"
                  style={{ animationDelay: 100 }}
                >
                  {rule.enabled ? "Disable" : "Enable"}
                </button>
              </div>

              {/* Export/Import */}
              <div className="mt-3 pt-3 border-t border-border">
                <button
                  className="text-xs text-gold/60 hover:text-gold transition-colors"
                >
                  Export Config
                </button>
                <button
                  className="text-xs text-gold/60 hover:text-gold transition-colors ml-2"
                >
                  Import Config
                </button>
              </div>
            </motion.div>
          ))}

          {/* Saved config preview */}
          <motion.div
            variants={cardVariants}
            initial="hidden"
            animate="visible"
            className="lg:col-span-2 rounded-xl bg-elevated border border-border p-6 reduce-motion"
            style={{ animationDelay: 200 }}
          >
            <h3 className="text-lg font-semibold text-elevated mb-4">
              <Eye className="mr-2" /> Live Preview
            </h3>
            
            <p className="text-sm text-muted-foreground mb-4">
              Configuration changes will affect PR analysis gate status and inline comment generation
            </p>
            
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span>Gate Status: <span className="text-gold" id="gate-status">PASS</span></span>
                <button
                  onClick={() => alert("Config exported!")}
                  className="text-gold hover:text-gold text-opacity-60 transition-colors"
                >
                  Export
                </button>
              </div>
              
              <div>
                <span>Complexity Threshold: </span>
                <span className="text-gold" id="complexity-threshold">{rules.find(r => r.id === "R101")?.threshold}</span>
              </div>
              
              <div>
                <span>Critical Security Enabled: </span>
                <span className="text-gold" id="critical-enabled">{rules.find(r => r.id === "R103")?.enabled ? "Yes" : "No"}</span>
              </div>
            </div>
          </motion.div>

        </motion.div>

        {/* Bottom actions */}
        <div className="mt-8 pt-8 border-t border-border">
          <button
            className="w-full bg-gold text-charcoal py-3 rounded-xl font-medium hover:bg-gold/90 transition-colors"
          >
            Save Configuration
          </button>
          <button
            className="w-full bg-elevated text-gold py-3 rounded-xl font-medium border border-gold hover:bg-gold/10 transition-colors ml-2"
          >
            Cancel
          </button>
        </div>

      </div>
    </section>
  );
}

interface RuleConfig {
  id: string;
  name: string;
  description: string;
  severity: "critical" | "high" | "medium" | "low";
  threshold: number;
  enabled: boolean;
  type: "complexity" | "anti-pattern" | "security" | "import";
}

function toggleRule(ruleId: string) {
  // Toggle rule enabled state
  console.log(`Toggling rule ${ruleId}`);
}