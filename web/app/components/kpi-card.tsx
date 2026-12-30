"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";

export interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ComponentType<{ className?: string }>;
  color?: "gold" | "purple" | "critical";
  sparklineData?: number[];
}

export function useReducedMotion() {
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    const mql = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mql.matches);
    const listener = () => setReduced(mql.matches);
    mql.addEventListener("change", listener);
    return () => mql.removeEventListener("change", listener);
  }, []);

  return reduced;
}

export function KPICard({
  title,
  value,
  subtitle,
  icon: Icon,
  color = "gold",
}: KPICardProps) {
  const reduced = useReducedMotion();
  const colorClass =
    color === "critical"
      ? "text-critical"
      : color === "purple"
        ? "text-purple"
        : "text-gold";

  return (
    <motion.div
      initial={reduced ? false : { y: 16, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: reduced ? 0 : 0.35 }}
      className="rounded-xl bg-elevated border border-border p-6 flex items-start gap-4"
    >
      <div className="w-10 h-10 rounded-lg bg-charcoal flex items-center justify-center shrink-0">
        <Icon className={`w-5 h-5 ${colorClass}`} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-elevated">{title}</p>
        <p className={`text-2xl font-semibold mt-1 ${colorClass}`}>{value}</p>
        {subtitle && (
          <p className="text-xs text-muted-foreground mt-1">{subtitle}</p>
        )}
      </div>
    </motion.div>
  );
}
