"use client";

import { ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import { googleLoginUrl } from "@/lib/api";

export default function LoginPage(): JSX.Element {
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(new URLSearchParams(window.location.search).get("error"));
  }, []);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--bg-secondary)] p-6">
      <section className="grid w-full max-w-5xl overflow-hidden rounded-2xl border border-[var(--border)] bg-white shadow-[var(--shadow-lg)] lg:grid-cols-[1.05fr_0.95fr]">
        <div className="p-8 lg:p-12">
          <div className="mb-8 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[var(--accent)] text-lg font-bold text-white">
              O
            </div>
            <span className="text-xl font-bold text-[var(--text-primary)]">OmarAI</span>
          </div>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full bg-[var(--accent-light)] px-3 py-1.5 text-sm font-semibold text-[var(--accent)]">
            <Sparkles size={16} />
            Daily operations for freelancers
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-[var(--text-primary)]">
            Turn your Gmail history into a daily action plan.
          </h1>
          <p className="mt-4 text-lg leading-8 text-[var(--text-secondary)]">
            Sign in with Google, connect Gmail read-only, sync real client emails, and let OmarAI reconstruct client memory.
          </p>
          {error ? (
            <div className="mt-6 rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--danger)] bg-[var(--danger-light)] p-4 text-sm font-semibold text-[var(--danger)]">
              {error}
            </div>
          ) : null}
          <a
            href={googleLoginUrl()}
            className="mt-8 inline-flex h-12 items-center gap-3 rounded-lg bg-[var(--accent)] px-5 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
          >
            Sign in with Google
            <ArrowRight size={17} />
          </a>
          <div className="mt-6 flex items-start gap-2 text-sm text-[var(--text-muted)]">
            <ShieldCheck className="mt-0.5 shrink-0 text-[var(--success)]" size={17} />
            OAuth tokens stay server-side. Gmail access is read-only.
          </div>
        </div>
        <div className="bg-[var(--accent-light)] p-8 lg:p-12">
          <div className="rounded-2xl bg-white p-6 shadow-[var(--shadow-md)]">
            <div className="mb-5 h-3 w-28 rounded-full bg-[var(--accent-light)]" />
            <div className="grid gap-3">
              {["Overdue invoice follow-up", "Scope approval pending", "Milestone ready to invoice"].map((item) => (
                <div key={item} className="rounded-xl border border-[var(--border)] p-4">
                  <p className="text-sm font-semibold text-[var(--text-primary)]">{item}</p>
                  <div className="mt-3 h-2 w-full rounded-full bg-[var(--bg-tertiary)]" />
                  <div className="mt-2 h-2 w-2/3 rounded-full bg-[var(--bg-tertiary)]" />
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
