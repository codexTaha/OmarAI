"use client";

import { Link2, Plus, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { AddClientPanel } from "@/components/AddClientPanel";
import { OnboardingFlow } from "@/components/OnboardingFlow";
import { Client, Workspace, connectGmail, getClients, getWorkspace, seedDemoData, syncGmail } from "@/lib/api";

function TopBar({ onAdd }: { onAdd: () => void }): JSX.Element {
  return (
    <div className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[var(--border)] bg-white px-8">
      <div>
        <h1 className="text-xl font-semibold text-[var(--text-primary)]">Clients</h1>
        <p className="text-sm text-[var(--text-muted)]">Manage client memory, emails, and context.</p>
      </div>
      <button
        type="button"
        onClick={onAdd}
        className="flex h-10 items-center gap-2 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
      >
        Add Client
        <Plus size={16} />
      </button>
    </div>
  );
}

function ContextChip({ ready }: { ready: boolean }): JSX.Element {
  return (
    <span
      className={[
        "rounded-md px-2.5 py-1 text-xs font-bold",
        ready
          ? "bg-[var(--success-light)] text-[var(--success)]"
          : "bg-[var(--bg-tertiary)] text-[var(--text-secondary)]",
      ].join(" ")}
    >
      {ready ? "Context Ready" : "Needs Setup"}
    </span>
  );
}

function SyncChip({ status }: { status: Client["sync_status"] }): JSX.Element {
  const normalized = status || "not_synced";
  const styles: Record<string, string> = {
    not_synced: "bg-[var(--bg-tertiary)] text-[var(--text-secondary)]",
    syncing: "bg-[var(--warning-light)] text-[#d97706]",
    synced: "bg-[var(--success-light)] text-[var(--success)]",
    error: "bg-[var(--danger-light)] text-[var(--danger)]",
  };
  const labels: Record<string, string> = {
    not_synced: "Not synced",
    syncing: "Syncing",
    synced: "Synced",
    error: "Sync error",
  };
  return (
    <span className={`rounded-md px-2.5 py-1 text-xs font-bold ${styles[normalized] || styles.not_synced}`}>
      {labels[normalized] || normalized}
    </span>
  );
}

function ClientCard({
  client,
  gmailConnected,
  syncing,
  onSync,
  onConnectGmail,
}: {
  client: Client;
  gmailConnected: boolean;
  syncing: boolean;
  onSync: (client: Client) => Promise<void>;
  onConnectGmail: () => Promise<void>;
}): JSX.Element {
  return (
    <article className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--border-hover)] hover:shadow-[var(--shadow-md)]">
      <div className="mb-5 flex items-start gap-4">
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[var(--accent)] text-lg font-bold text-white">
          {client.name.charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0">
          <h2 className="truncate font-semibold text-[var(--text-primary)]">{client.name}</h2>
          <p className="mt-1 truncate text-sm text-[var(--text-muted)]">{client.email || `${client.source || "Imported"} contact`}</p>
        </div>
      </div>
      <div className="mb-5 flex flex-wrap gap-2">
        <ContextChip ready={Boolean(client.context_summary)} />
        <SyncChip status={syncing ? "syncing" : client.sync_status} />
      </div>
      <div className="grid gap-2">
        <button
          type="button"
          onClick={() => void (gmailConnected ? onSync(client) : onConnectGmail())}
          disabled={syncing}
          className="flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-[var(--accent)] text-sm font-semibold text-white hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {syncing ? <RefreshCw size={15} className="animate-spin" /> : <RefreshCw size={15} />}
          {gmailConnected ? "Sync Now" : "Connect Gmail"}
        </button>
        <Link
          href={`/clients/${client.id}`}
          className="flex h-10 w-full items-center justify-center rounded-lg border border-[var(--accent)] text-sm font-semibold text-[var(--accent)] hover:bg-[var(--accent-light)]"
        >
          View →
        </Link>
      </div>
    </article>
  );
}

export default function ClientsPage(): JSX.Element {
  const [clients, setClients] = useState<Client[]>([]);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [loading, setLoading] = useState(true);
  const [panelOpen, setPanelOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [syncingClientId, setSyncingClientId] = useState<string | null>(null);

  async function loadClients(): Promise<void> {
    setLoading(true);
    setError(null);
    try {
      const [clientResult, workspaceResult] = await Promise.all([getClients(), getWorkspace()]);
      setClients(clientResult);
      setWorkspace(workspaceResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load clients.");
    } finally {
      setLoading(false);
    }
  }

  async function handleLoadDemo(): Promise<void> {
    await seedDemoData();
    await loadClients();
  }

  async function handleConnectGmail(): Promise<void> {
    const response = await connectGmail();
    window.location.href = response.auth_url;
  }

  async function handleSync(client: Client): Promise<void> {
    setSyncingClientId(client.id);
    setError(null);
    try {
      await syncGmail(client.id);
      await loadClients();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sync Gmail for this client.");
    } finally {
      setSyncingClientId(null);
    }
  }

  useEffect(() => {
    void loadClients();
  }, []);

  const gmailConnected = workspace?.gmail_status === "connected";

  return (
    <>
      <TopBar onAdd={() => setPanelOpen(true)} />
      {loading ? (
        <div className="grid gap-5 p-8 md:grid-cols-2 xl:grid-cols-3">
          <div className="skeleton h-56 rounded-xl" />
          <div className="skeleton h-56 rounded-xl" />
          <div className="skeleton h-56 rounded-xl" />
        </div>
      ) : clients.length ? (
        <div className="p-8">
          {!gmailConnected ? (
            <div className="mb-5 rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <Link2 className="mt-1 text-[var(--accent)]" size={20} />
                  <div>
                    <h2 className="font-semibold text-[var(--text-primary)]">Connect Gmail for live sync</h2>
                    <p className="mt-1 text-sm text-[var(--text-secondary)]">
                      OmarAI uses read-only Gmail access and keeps messages isolated to your workspace.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void handleConnectGmail()}
                  className="h-10 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
                >
                  Connect Gmail
                </button>
              </div>
            </div>
          ) : null}
          {error ? (
            <div className="mb-5 rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--danger)] bg-white p-4 text-sm text-[var(--danger)] shadow-[var(--shadow-sm)]">
              {error}
            </div>
          ) : null}
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {clients.map((client) => (
              <ClientCard
                key={client.id}
                client={client}
                gmailConnected={gmailConnected}
                syncing={syncingClientId === client.id}
                onSync={handleSync}
                onConnectGmail={handleConnectGmail}
              />
            ))}
          </div>
        </div>
      ) : (
        <OnboardingFlow
          onAddFirstClient={() => setPanelOpen(true)}
          onConnectGmail={handleConnectGmail}
          onLoadDemo={handleLoadDemo}
          gmailConnected={gmailConnected}
        />
      )}
      <AddClientPanel open={panelOpen} onClose={() => setPanelOpen(false)} onComplete={loadClients} />
    </>
  );
}
