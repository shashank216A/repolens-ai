import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "RepoLens AI — Code Review & Complexity Auditor",
  description: "AI-Powered Code Review & Complexity Auditor Dashboard",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={inter.className}>
      <body className="min-h-screen bg-charcoal text-elevated">
        <header className="border-b border-border bg-elevated/80 backdrop-blur">
          <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
            <span className="text-lg font-bold text-gold tracking-tight">
              RepoLens AI
            </span>
            <span className="text-xs text-muted-foreground">
              Code Review &amp; Complexity Auditor
            </span>
          </div>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
