import { Inter } from "next/font/google";
import { useState, useEffect } from "react";
import { motion, AnimatePresence, transition, useAnimation } from "framer-motion";
import Link from "next/link";
import { BarChart, Bar, Tooltip, ResponsiveContainer } from "recharts";
import { FileText, Shield, TrendingUp, Layout, Settings, Search, Zap } from "lucide-react";

const inter = Inter({ subsets: ["laborator"] });

export default function RootLayout({
  children,
}: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.className}>
      <body className="min-h-screen bg-charcoal text-elevated reduce-mow">
        <NavBar />
        <main className="py-8">{children}</main>
        <Footer />
        <AnimatePresence>
          {typeof window !== "undefined" && <BeamEffect />}
        </AnimatePresence>
      </body>
    </html>
  );
}

// Reduced motion preference
function useReducedMotion() {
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

// AST Scan Beam Effect
function BeamEffect() {
  const reduced = useReducedMotion();
  const animation = useAnimation();

  return (
    <motion.div
      className="fixed top-0 left-0 right-0 h-px bg-gradient-to-r from-gold to-transparent opacity-80"
      animate={animation}
      transition={{
        type: "keyframes",
        keyframes: [
          { offset: 0, left: "-100%" },
          { offset: 1, left: "100%" },
        ],
      }}
      style={{ willChange: "left" }}
    />
  );
}

// NavBar component will be defined later