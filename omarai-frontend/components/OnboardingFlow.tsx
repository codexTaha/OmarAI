"use client";

import { BarChart3, CheckCircle2, Database, FileText, Inbox, Link2, Sparkles, Users } from "lucide-react";
import { useState } from "react";

const steps = [
  "Sign in with Google",
  "Connect Gmail",
  "Add your first client",
  "Sync and reconstruct context",
];

const tips = [
  "Use a real client email for the best AI context.",
  "You can seed demo data if you want to test quickly.",
  "Reconstruct Context after Gmail ingestion for the best results.",
];

export function OnboardingFlow({
  onAddFirstClient,
  onConnectGmail,
  onLoadDemo,
  gmailConnected,
}: {
  onAddFirstClient: () => void;
  onConnectGmail: () => Promise<void>;
  onLoadDemo: () => Promise<void>;
  gmailConnected: boolean;
}): JSX.Element {
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [instructionOpen, setInstructionOpen] = useState(false);

  async function handleLoadDemo(): Promise<void> {
    setLoadingDemo(true);
    try {
      await onLoadDemo();
    } catch {
      setInstructionOpen(true);
    } finally {
      setLoadingDemo(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-64px)] items-center justify-center bg-[var(--bg-secondary)] p-8">
      <section className="w-full max-w-5xl rounded-2xl border border-[var(--border)] bg-white p-8 shadow-[var(--shadow-md)]">
        <div className="grid gap-8 lg:grid-cols-[1.1fr_0.9fr]">
          <div>
            <div className="mb-5 inline-flex items-center gap-2 rounded-full bg-[var(--accent-light)] px-3 py-1.5 text-sm font-semibold text-[var(--accent)]">
              <Sparkles size={16} />
              First-time setup
            </div>
            <h1 className="text-4xl font-bold tracking-tight text-[var(--text-primary)]">Welcome to OmarAI</h1>
            <p className="mt-3 text-lg text-[var(--text-secondary)]">Set up your first client in under 2 minutes.</p>

            <div className="mt-8 grid gap-3">
              {steps.map((step, index) => (
                <div key={step} className="flex items-center gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-secondary)] p-4">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--accent)] text-sm font-bold text-white">
                    {index + 1}
                  </div>
                  <span className="font-semibold text-[var(--text-primary)]">{step}</span>
                  <CheckCircle2 className="ml-auto text-[var(--success)]" size={18} />
                </div>
              ))}
            </div>

            <div className="mt-8 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => void onConnectGmail()}
                className={[
                  "h-11 rounded-lg px-5 text-sm font-semibold",
                  gmailConnected
                    ? "border border-[var(--success)] bg-[var(--success-light)] text-[var(--success)]"
                    : "bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)]",
                ].join(" ")}
              >
                {gmailConnected ? "Gmail Connected" : "Connect Gmail"}
              </button>
              <button
                type="button"
                onClick={onAddFirstClient}
                className="h-11 rounded-lg border border-[var(--accent)] bg-white px-5 text-sm font-semibold text-[var(--accent)] hover:bg-[var(--accent-light)]"
              >
                Add First Client
              </button>
              <button
                type="button"
                onClick={handleLoadDemo}
                disabled={loadingDemo}
                className="h-11 rounded-lg border border-[var(--border)] bg-white px-5 text-sm font-semibold text-[var(--text-secondary)] hover:border-[var(--border-hover)] hover:bg-[var(--bg-secondary)]"
              >
                {loadingDemo ? "Loading Demo..." : "Load Demo Data"}
              </button>
            </div>

            <div className="mt-7 grid gap-2">
              {tips.map((tip) => (
                <div key={tip} className="flex items-start gap-2 text-sm text-[var(--text-secondary)]">
                  <CheckCircle2 className="mt-0.5 shrink-0 text-[var(--success)]" size={16} />
                  {tip}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-secondary)] p-6">
            <div className="rounded-xl bg-white p-5 shadow-[var(--shadow-sm)]">
              <div className="mb-5 flex items-center justify-between">
                <div className="h-3 w-28 rounded-full bg-[var(--accent-light)]" />
                <BarChart3 className="text-[var(--accent)]" size={24} />
              </div>
              <div className="grid gap-3">
                <div className="flex items-center gap-3 rounded-xl border border-[var(--border)] p-3">
                  <Link2 className={gmailConnected ? "text-[var(--success)]" : "text-[var(--accent)]"} size={22} />
                  <div className="min-w-0 flex-1">
                    <div className="h-3 w-32 rounded-full bg-[var(--bg-tertiary)]" />
                    <div className="mt-2 h-2 w-28 rounded-full bg-[var(--bg-tertiary)]" />
                  </div>
                </div>
                <div className="flex items-center gap-3 rounded-xl border border-[var(--border)] p-3">
                  <Users className="text-[var(--accent)]" size={22} />
                  <div className="min-w-0 flex-1">
                    <div className="h-3 w-28 rounded-full bg-[var(--bg-tertiary)]" />
                    <div className="mt-2 h-2 w-40 rounded-full bg-[var(--bg-tertiary)]" />
                  </div>
                </div>
                <div className="flex items-center gap-3 rounded-xl border border-[var(--border)] p-3">
                  <Inbox className="text-[var(--warning)]" size={22} />
                  <div className="min-w-0 flex-1">
                    <div className="h-3 w-36 rounded-full bg-[var(--bg-tertiary)]" />
                    <div className="mt-2 h-2 w-24 rounded-full bg-[var(--bg-tertiary)]" />
                  </div>
                </div>
                <div className="flex items-center gap-3 rounded-xl border border-[var(--border)] p-3">
                  <FileText className="text-[var(--success)]" size={22} />
                  <div className="min-w-0 flex-1">
                    <div className="h-3 w-32 rounded-full bg-[var(--bg-tertiary)]" />
                    <div className="mt-2 h-2 w-44 rounded-full bg-[var(--bg-tertiary)]" />
                  </div>
                </div>
              </div>
              <div className="mt-5 rounded-xl bg-[var(--accent)] p-4 text-white">
                <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
                  <Sparkles size={16} />
                  Daily brief ready
                </div>
                <div className="h-2 w-full rounded-full bg-white/30" />
                <div className="mt-2 h-2 w-2/3 rounded-full bg-white/30" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {instructionOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-[var(--shadow-lg)]">
            <div className="mb-4 flex items-center gap-2">
              <Database className="text-[var(--accent)]" size={20} />
              <h2 className="text-lg font-semibold text-[var(--text-primary)]">Load demo data manually</h2>
            </div>
            <p className="text-sm leading-6 text-[var(--text-secondary)]">
              Run python seed_demo.py in the backend folder.
            </p>
            <pre className="mt-4 rounded-lg bg-[var(--bg-tertiary)] p-4 text-sm text-[var(--text-primary)]">
              cd omarai-backend{"\n"}python seed_demo.py
            </pre>
            <button
              type="button"
              onClick={() => setInstructionOpen(false)}
              className="mt-5 h-10 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
            >
              Got it
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
