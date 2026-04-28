"use client";

import { CheckCircle2, Link2, Loader2, PlugZap, RefreshCw, Trash2, XCircle } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  ConnectorStatus,
  disconnectConnector,
  getConnectors,
  setDriveFolder,
  startConnector,
  syncConnector,
} from "@/lib/api";

type ToastKind = "success" | "error";
type Toast = { type: ToastKind; message: string } | null;

declare global {
  interface Window {
    google?: {
      accounts?: {
        oauth2?: {
          initTokenClient: (config: {
            client_id: string;
            scope: string;
            callback: (response: { access_token?: string; error?: string }) => void;
          }) => { requestAccessToken: () => void };
        };
      };
      picker?: {
        Action: { PICKED: string };
        DocsView: new (viewId?: unknown) => {
          setIncludeFolders: (value: boolean) => unknown;
          setSelectFolderEnabled: (value: boolean) => unknown;
          setMimeTypes: (value: string) => unknown;
        };
        DocsViewMode: { LIST: string };
        Feature: { NAV_HIDDEN: string };
        PickerBuilder: new () => {
          addView: (view: unknown) => unknown;
          enableFeature: (feature: string) => unknown;
          setAppId: (appId: string) => unknown;
          setOAuthToken: (token: string) => unknown;
          setDeveloperKey: (key: string) => unknown;
          setCallback: (callback: (data: { action: string; docs?: Array<{ id: string }> }) => void) => unknown;
          build: () => { setVisible: (visible: boolean) => void };
        };
        ViewId: { FOLDERS: string };
      };
    };
    gapi?: {
      load: (name: string, callback: () => void) => void;
    };
  }
}

const statusStyles: Record<ConnectorStatus["status"], string> = {
  not_connected: "bg-[var(--bg-tertiary)] text-[var(--text-secondary)]",
  connected: "bg-[var(--success-light)] text-[var(--success)]",
  syncing: "bg-[var(--accent-light)] text-[var(--accent)]",
  error: "bg-[var(--danger-light)] text-[var(--danger)]",
};

function ToastBanner({ toast, onClose }: { toast: Toast; onClose: () => void }): JSX.Element | null {
  if (!toast) return null;
  return (
    <div className="fixed bottom-6 right-6 z-50 flex max-w-sm items-start gap-3 rounded-xl border bg-white p-4 shadow-[var(--shadow-lg)]">
      {toast.type === "success" ? <CheckCircle2 className="text-[var(--success)]" size={18} /> : <XCircle className="text-[var(--danger)]" size={18} />}
      <p className="text-sm font-semibold text-[var(--text-primary)]">{toast.message}</p>
      <button type="button" onClick={onClose} className="ml-auto text-[var(--text-muted)]">×</button>
    </div>
  );
}

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`);
    if (existing) {
      resolve();
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Could not load ${src}`));
    document.body.appendChild(script);
  });
}

export default function ConnectionsPage(): JSX.Element {
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [toast, setToast] = useState<Toast>(null);

  const drive = useMemo(() => connectors.find((connector) => connector.id === "drive"), [connectors]);

  const showToast = useCallback((type: ToastKind, message: string): void => {
    setToast({ type, message });
    window.setTimeout(() => setToast(null), 4500);
  }, []);

  const loadConnectors = useCallback(async (): Promise<void> => {
    setLoading(true);
    try {
      setConnectors(await getConnectors());
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Could not load connectors.");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  async function handleConnect(connector: ConnectorStatus): Promise<void> {
    setActiveId(connector.id);
    try {
      const response = await startConnector(connector.id);
      window.location.href = response.auth_url;
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : `Could not connect ${connector.name}.`);
      setActiveId(null);
    }
  }

  async function handleSync(connector: ConnectorStatus): Promise<void> {
    setActiveId(connector.id);
    setConnectors((current) => current.map((item) => (item.id === connector.id ? { ...item, status: "syncing" } : item)));
    try {
      const result = await syncConnector(connector.id);
      showToast("success", `${connector.name} synced — ${result.records} records updated`);
      await loadConnectors();
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : `${connector.name} sync failed.`);
      await loadConnectors();
    } finally {
      setActiveId(null);
    }
  }

  async function handleDisconnect(connector: ConnectorStatus): Promise<void> {
    if (!window.confirm(`Disconnect ${connector.name}? OmarAI will stop syncing this app.`)) return;
    setActiveId(connector.id);
    try {
      await disconnectConnector(connector.id);
      showToast("success", `${connector.name} disconnected.`);
      await loadConnectors();
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : `Could not disconnect ${connector.name}.`);
    } finally {
      setActiveId(null);
    }
  }

  const openDrivePicker = useCallback(async (): Promise<void> => {
    const apiKey = process.env.NEXT_PUBLIC_GOOGLE_PICKER_API_KEY || "";
    const appId = process.env.NEXT_PUBLIC_GOOGLE_APP_ID || "";
    const clientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "";
    if (!apiKey || !appId || !clientId) {
      showToast("error", "Google Picker env vars are missing.");
      return;
    }
    await Promise.all([loadScript("https://apis.google.com/js/api.js"), loadScript("https://accounts.google.com/gsi/client")]);
    await new Promise<void>((resolve) => window.gapi?.load("picker", resolve));
    const tokenClient = window.google?.accounts?.oauth2?.initTokenClient({
      client_id: clientId,
      scope: "https://www.googleapis.com/auth/drive.file",
      callback: async (response) => {
        if (!response.access_token || !window.google?.picker) {
          showToast("error", "Could not open Google Picker.");
          return;
        }
        const view = new window.google.picker.DocsView(window.google.picker.ViewId.FOLDERS);
        view.setIncludeFolders(true);
        view.setSelectFolderEnabled(true);
        view.setMimeTypes("application/vnd.google-apps.folder");
        const builder = new window.google.picker.PickerBuilder();
        builder.addView(view);
        builder.enableFeature(window.google.picker.Feature.NAV_HIDDEN);
        builder.setAppId(appId);
        builder.setOAuthToken(response.access_token);
        builder.setDeveloperKey(apiKey);
        builder.setCallback(async (data) => {
          if (data.action !== window.google?.picker?.Action.PICKED || !data.docs?.[0]?.id) return;
          await setDriveFolder(data.docs[0].id);
          showToast("success", "Folder linked ✓");
          await loadConnectors();
        });
        const picker = builder.build();
        picker.setVisible(true);
      },
    });
    tokenClient?.requestAccessToken();
  }, [loadConnectors, showToast]);

  useEffect(() => {
    void loadConnectors();
  }, [loadConnectors]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const connected = params.get("connected");
    if (!connected || connectors.length === 0) return;
    const connector = connectors.find((item) => item.id === connected);
    if (connector) showToast("success", `${connector.name} connected successfully ✓`);
    if (connected === "drive" && !(drive?.extra || {}).folder_id) {
      void openDrivePicker();
    }
    window.history.replaceState({}, "", "/settings/connections");
  }, [connectors, drive, openDrivePicker, showToast]);

  return (
    <>
      <div className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[var(--border)] bg-white px-8">
        <div>
          <h1 className="text-xl font-semibold text-[var(--text-primary)]">Connected Apps</h1>
          <p className="text-sm text-[var(--text-muted)]">Link your tools. OmarAI will read and sync your data automatically.</p>
        </div>
        <button
          type="button"
          onClick={() => void loadConnectors()}
          className="flex h-9 items-center gap-2 rounded-lg border border-[var(--border)] px-3 text-sm font-semibold text-[var(--text-secondary)] hover:bg-[var(--bg-secondary)]"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      <main className="p-8">
        {loading ? (
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="skeleton h-56 rounded-xl" />
            <div className="skeleton h-56 rounded-xl" />
            <div className="skeleton h-56 rounded-xl" />
            <div className="skeleton h-56 rounded-xl" />
          </div>
        ) : (
          <div className="grid gap-5 lg:grid-cols-2">
            {connectors.map((connector) => {
              const busy = activeId === connector.id || connector.status === "syncing";
              const connected = connector.status === "connected";
              return (
                <article key={connector.id} className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
                  <div className="mb-4 flex items-start gap-4">
                    <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[var(--accent-light)] text-2xl">{connector.icon}</div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-3">
                        <h2 className="font-semibold text-[var(--text-primary)]">{connector.name}</h2>
                        <span className={`rounded-md px-2.5 py-1 text-xs font-bold ${statusStyles[connector.status]}`}>
                          {connector.status === "not_connected" ? "Not Connected" : connector.status === "syncing" ? "Syncing..." : connector.status === "error" ? "Error — Reconnect" : "Connected"}
                        </span>
                      </div>
                      <p className="mt-1 text-sm leading-6 text-[var(--text-secondary)]">{connector.description}</p>
                      {connector.connected_at ? (
                        <p className="mt-2 text-xs text-[var(--text-muted)]">Connected {new Date(connector.connected_at).toLocaleDateString()}</p>
                      ) : null}
                      {!connector.available ? <p className="mt-2 text-xs font-semibold text-[var(--warning)]">Setup needed: {connector.setup_message}</p> : null}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {!connected || connector.status === "error" ? (
                      <button
                        type="button"
                        disabled={!connector.available || busy}
                        onClick={() => void handleConnect(connector)}
                        className="flex h-10 items-center gap-2 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)] disabled:opacity-50"
                      >
                        {busy ? <Loader2 size={16} className="animate-spin" /> : <PlugZap size={16} />}
                        {connector.status === "error" ? "Reconnect" : "Connect"}
                      </button>
                    ) : (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleSync(connector)}
                          className="flex h-10 items-center gap-2 rounded-lg border border-[var(--accent)] px-4 text-sm font-semibold text-[var(--accent)] hover:bg-[var(--accent-light)]"
                        >
                          {busy ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}
                          Sync Now
                        </button>
                        {connector.id === "drive" ? (
                          <button
                            type="button"
                            onClick={() => void openDrivePicker()}
                            className="flex h-10 items-center gap-2 rounded-lg border border-[var(--border)] px-4 text-sm font-semibold text-[var(--text-secondary)] hover:bg-[var(--bg-secondary)]"
                          >
                            <Link2 size={16} />
                            Choose Folder
                          </button>
                        ) : null}
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleDisconnect(connector)}
                          className="flex h-10 items-center gap-2 rounded-lg px-3 text-sm font-semibold text-[var(--danger)] hover:bg-[var(--danger-light)]"
                        >
                          <Trash2 size={16} />
                          Disconnect
                        </button>
                      </>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </main>
      <ToastBanner toast={toast} onClose={() => setToast(null)} />
    </>
  );
}
