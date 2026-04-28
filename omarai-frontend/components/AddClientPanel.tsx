"use client";

import { ArrowLeft, CheckCircle2, FileText, Loader2, Mail, MessageSquare, Search, UserPlus, X } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";

import {
  ClientCreatePayload,
  ConnectorStatus,
  ContactSuggestion,
  createClient,
  getConnectors,
  getContacts,
  syncConnector,
  syncGmail,
} from "@/lib/api";

type ImportSource = "gmail" | "slack" | "notion" | "manual";
type Screen = "source" | "details" | "progress";
type ProgressStep = "idle" | "creating" | "syncing" | "done";

const SOURCE_META: Record<ImportSource, { label: string; description: string; icon: typeof Mail; iconClass: string }> = {
  gmail: {
    label: "From Gmail",
    description: "Import from your email history",
    icon: Mail,
    iconClass: "bg-blue-50 text-blue-600",
  },
  slack: {
    label: "From Slack",
    description: "Import from your Slack workspace",
    icon: MessageSquare,
    iconClass: "bg-purple-50 text-purple-600",
  },
  notion: {
    label: "From Notion",
    description: "Import from your Notion workspace",
    icon: FileText,
    iconClass: "bg-slate-100 text-slate-700",
  },
  manual: {
    label: "Add Manually",
    description: "Enter name and email yourself",
    icon: UserPlus,
    iconClass: "bg-[var(--accent-light)] text-[var(--accent)]",
  },
};

function sourceLabel(source: ImportSource): string {
  return source === "manual" ? "manual entry" : SOURCE_META[source].label.replace("From ", "");
}

function ProgressSteps({ step, source }: { step: ProgressStep; source: ImportSource }): JSX.Element {
  const steps = [
    { key: "creating", label: "Client created" },
    { key: "syncing", label: source === "manual" ? "Saving details" : `Syncing data from ${sourceLabel(source)}` },
    { key: "done", label: "Done" },
  ] as const;
  const activeIndex = step === "idle" ? -1 : steps.findIndex((item) => item.key === step);

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-secondary)] p-4">
      <div className="mb-4 h-2 overflow-hidden rounded-full bg-[var(--bg-tertiary)]">
        <div
          className="h-full rounded-full bg-[var(--accent)] transition-all duration-200"
          style={{ width: `${step === "idle" ? 0 : ((activeIndex + 1) / steps.length) * 100}%` }}
        />
      </div>
      <div className="grid gap-3">
        {steps.map((item, index) => {
          const complete = activeIndex > index || step === "done";
          const active = activeIndex === index && step !== "done";
          return (
            <div key={item.key} className="flex items-center gap-2 text-sm">
              {complete ? (
                <CheckCircle2 size={16} className="text-[var(--success)]" />
              ) : active ? (
                <Loader2 size={16} className="animate-spin text-[var(--accent)]" />
              ) : (
                <span className="h-4 w-4 rounded-full border border-[var(--border-hover)]" />
              )}
              <span className={active || complete ? "font-medium text-[var(--text-primary)]" : "text-[var(--text-muted)]"}>
                {item.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function SourceCard({
  source,
  selected,
  onClick,
}: {
  source: ImportSource;
  selected: boolean;
  onClick: () => void;
}): JSX.Element {
  const meta = SOURCE_META[source];
  const Icon = meta.icon;
  return (
    <button
      type="button"
      onClick={onClick}
      className={[
        "rounded-xl border bg-white p-4 text-left shadow-[var(--shadow-sm)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--border-hover)] hover:shadow-[var(--shadow-md)]",
        selected ? "border-[var(--accent)] bg-[var(--accent-light)]" : "border-[var(--border)]",
      ].join(" ")}
    >
      <span className={`mb-4 flex h-10 w-10 items-center justify-center rounded-lg ${meta.iconClass}`}>
        <Icon size={20} />
      </span>
      <span className="block font-semibold text-[var(--text-primary)]">{meta.label}</span>
      <span className="mt-1 block text-sm leading-5 text-[var(--text-secondary)]">{meta.description}</span>
    </button>
  );
}

function ContactRow({
  contact,
  selected,
  onSelect,
}: {
  contact: ContactSuggestion;
  selected: boolean;
  onSelect: () => void;
}): JSX.Element {
  const title = contact.name || contact.email || contact.slack_id || contact.notion_page_id || "Unknown contact";
  return (
    <button
      type="button"
      onClick={onSelect}
      className={[
        "flex w-full items-center gap-3 rounded-xl border p-3 text-left transition-all duration-200 hover:border-[var(--border-hover)] hover:bg-[var(--bg-secondary)]",
        selected ? "border-[var(--accent)] bg-[var(--accent-light)]" : "border-[var(--border)] bg-white",
      ].join(" ")}
    >
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--accent)] text-sm font-bold text-white">
        {title.charAt(0).toUpperCase()}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold text-[var(--text-primary)]">{title}</span>
        <span className="mt-0.5 block truncate text-xs text-[var(--text-muted)]">{contact.email || "No email available"}</span>
      </span>
      <span className="rounded-md bg-[var(--bg-tertiary)] px-2 py-1 text-[11px] font-bold uppercase text-[var(--text-secondary)]">
        {contact.source}
      </span>
    </button>
  );
}

export function AddClientPanel({
  open,
  onClose,
  onComplete,
}: {
  open: boolean;
  onClose: () => void;
  onComplete: () => Promise<void>;
}): JSX.Element | null {
  const [screen, setScreen] = useState<Screen>("source");
  const [selectedSource, setSelectedSource] = useState<ImportSource>("manual");
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [contacts, setContacts] = useState<ContactSuggestion[]>([]);
  const [selectedContact, setSelectedContact] = useState<ContactSuggestion | null>(null);
  const [search, setSearch] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [whatsappNumber, setWhatsappNumber] = useState("");
  const [slackId, setSlackId] = useState<string | null>(null);
  const [notionPageId, setNotionPageId] = useState<string | null>(null);
  const [loadingSources, setLoadingSources] = useState(false);
  const [progress, setProgress] = useState<ProgressStep>("idle");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const connectedSources = useMemo(
    () =>
      connectors
        .filter((connector) => ["gmail", "slack", "notion"].includes(connector.id) && connector.status === "connected")
        .map((connector) => connector.id as ImportSource),
    [connectors],
  );

  const sourceOptions = useMemo(() => {
    const options: ImportSource[] = connectedSources.filter((source) => source !== "manual");
    options.push("manual");
    return options;
  }, [connectedSources]);

  const sourceContacts = useMemo(() => {
    const query = search.trim().toLowerCase();
    return contacts
      .filter((contact) => contact.source === selectedSource)
      .filter((contact) => {
        if (!query) {
          return true;
        }
        return [contact.name, contact.email, contact.slack_id, contact.notion_page_id].some((value) =>
          String(value || "").toLowerCase().includes(query),
        );
      });
  }, [contacts, search, selectedSource]);

  function resetForm(): void {
    setScreen("source");
    setSelectedSource("manual");
    setConnectors([]);
    setContacts([]);
    setSelectedContact(null);
    setSearch("");
    setName("");
    setEmail("");
    setWhatsappNumber("");
    setSlackId(null);
    setNotionPageId(null);
    setProgress("idle");
    setError(null);
    setNotice(null);
  }

  function applySource(source: ImportSource, nextScreen: Screen = "details"): void {
    setSelectedSource(source);
    setSelectedContact(null);
    setSearch("");
    setName("");
    setEmail("");
    setWhatsappNumber("");
    setSlackId(null);
    setNotionPageId(null);
    setScreen(nextScreen);
  }

  function applyContact(contact: ContactSuggestion): void {
    setSelectedContact(contact);
    setName(contact.name || contact.email?.split("@")[0] || "");
    setEmail(contact.email || "");
    setSlackId(contact.slack_id || null);
    setNotionPageId(contact.notion_page_id || null);
  }

  useEffect(() => {
    if (!open) {
      return;
    }

    let cancelled = false;
    async function loadSources(): Promise<void> {
      resetForm();
      setLoadingSources(true);
      try {
        const [connectorResult, contactResult] = await Promise.all([getConnectors(), getContacts()]);
        if (cancelled) {
          return;
        }
        setConnectors(connectorResult);
        setContacts(contactResult.contacts);
        const connected = connectorResult
          .filter((connector) => ["gmail", "slack", "notion"].includes(connector.id) && connector.status === "connected")
          .map((connector) => connector.id as ImportSource);
        if (connected.length === 0) {
          applySource("manual");
        } else if (connected.length === 1 && connected[0] === "gmail") {
          applySource("gmail");
        } else {
          setScreen("source");
          setSelectedSource(connected[0] || "manual");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load connected platforms.");
        applySource("manual");
      } finally {
        if (!cancelled) {
          setLoadingSources(false);
        }
      }
    }

    void loadSources();
    return () => {
      cancelled = true;
    };
  }, [open]);

  if (!open) {
    return null;
  }

  function closePanel(): void {
    if (progress === "creating" || progress === "syncing") {
      return;
    }
    resetForm();
    onClose();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);
    setNotice(null);

    const trimmedName = name.trim();
    const trimmedEmail = email.trim();
    if (!trimmedName) {
      setError("Client name is required.");
      return;
    }
    if ((selectedSource === "manual" || selectedSource === "gmail") && !trimmedEmail) {
      setError("Client email is required for this source.");
      return;
    }

    setScreen("progress");
    setProgress("creating");
    try {
      const payload: ClientCreatePayload = {
        name: trimmedName,
        email: trimmedEmail || null,
        whatsapp_number: whatsappNumber.trim() || null,
        source: selectedSource,
        slack_id: slackId,
        notion_page_id: notionPageId,
      };
      const client = await createClient(payload);
      setProgress("syncing");

      let syncNotice: string | null = null;
      try {
        if (selectedSource === "gmail" && client.email) {
          await syncGmail(client.id);
        } else if (selectedSource === "slack") {
          await syncConnector("slack");
        } else if (selectedSource === "notion") {
          await syncConnector("notion");
        }
      } catch (syncError) {
        syncNotice =
          syncError instanceof Error
            ? `Client added. ${sourceLabel(selectedSource)} sync is waiting: ${syncError.message}`
            : `Client added. ${sourceLabel(selectedSource)} sync can be retried from Connections.`;
        setNotice(syncNotice);
      }

      setProgress("done");
      await onComplete();
      window.setTimeout(() => {
        resetForm();
        onClose();
      }, syncNotice ? 1800 : 900);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add client.");
      setScreen("details");
      setProgress("idle");
    }
  }

  const isPlatformSource = selectedSource !== "manual";
  const panelTitle = screen === "source" ? "Add a Client" : selectedSource === "manual" ? "Add Manually" : SOURCE_META[selectedSource].label;

  return (
    <div className="fixed inset-0 z-50 bg-black/35">
      <aside className="slide-over ml-auto flex h-full w-full max-w-[460px] flex-col bg-white shadow-[var(--shadow-lg)]">
        <div className="flex h-16 items-center justify-between border-b border-[var(--border)] px-6">
          <div>
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">{panelTitle}</h2>
            <p className="text-xs text-[var(--text-muted)]">
              {screen === "source" ? "Choose how to add this client" : "Review details before saving"}
            </p>
          </div>
          <button
            type="button"
            onClick={closePanel}
            className="flex h-9 w-9 items-center justify-center rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-tertiary)] hover:text-[var(--text-primary)]"
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </div>

        {loadingSources ? (
          <div className="flex flex-1 items-center justify-center">
            <Loader2 className="animate-spin text-[var(--accent)]" size={26} />
          </div>
        ) : screen === "source" ? (
          <div className="grid gap-5 p-6">
            <div className="grid gap-3 sm:grid-cols-2">
              {sourceOptions.map((source) => (
                <SourceCard key={source} source={source} selected={selectedSource === source} onClick={() => applySource(source)} />
              ))}
            </div>
            {error ? (
              <div className="rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--danger)] bg-[var(--danger-light)] p-4 text-sm text-[var(--danger)]">
                {error}
              </div>
            ) : null}
          </div>
        ) : screen === "progress" ? (
          <div className="grid gap-5 p-6">
            <div className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
              <p className="text-sm text-[var(--text-muted)]">Adding</p>
              <h3 className="mt-1 text-lg font-semibold text-[var(--text-primary)]">{name}</h3>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">{email || sourceLabel(selectedSource)}</p>
            </div>
            <ProgressSteps step={progress} source={selectedSource} />
            {notice ? (
              <div className="rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--warning)] bg-[var(--warning-light)] p-4 text-sm text-[#92400e]">
                {notice}
              </div>
            ) : null}
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="flex flex-1 flex-col overflow-hidden">
            <div className="flex-1 overflow-y-auto p-6">
              {sourceOptions.length > 1 ? (
                <button
                  type="button"
                  onClick={() => setScreen("source")}
                  className="mb-5 flex items-center gap-2 text-sm font-semibold text-[var(--accent)] hover:text-[var(--accent-hover)]"
                >
                  <ArrowLeft size={16} />
                  Back to sources
                </button>
              ) : null}

              {isPlatformSource ? (
                <div className="mb-5 grid gap-3">
                  <div className="relative">
                    <Search size={16} className="pointer-events-none absolute left-3 top-3 text-[var(--text-muted)]" />
                    <input
                      value={search}
                      onChange={(event) => setSearch(event.target.value)}
                      placeholder={`Search ${sourceLabel(selectedSource)} contacts`}
                      className="h-10 w-full rounded-lg border border-[var(--border)] pl-9 pr-3 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)]"
                    />
                  </div>
                  <div className="max-h-56 overflow-y-auto rounded-xl border border-[var(--border)] bg-[var(--bg-secondary)] p-2">
                    {sourceContacts.length ? (
                      <div className="grid gap-2">
                        {sourceContacts.map((contact) => (
                          <ContactRow
                            key={`${contact.source}-${contact.email || contact.slack_id || contact.notion_page_id || contact.name}`}
                            contact={contact}
                            selected={selectedContact === contact}
                            onSelect={() => applyContact(contact)}
                          />
                        ))}
                      </div>
                    ) : (
                      <div className="rounded-lg border border-dashed border-[var(--border)] bg-white p-4 text-sm text-[var(--text-secondary)]">
                        No contacts found yet. Sync {sourceLabel(selectedSource)} from Connections, or fill the fields below manually.
                      </div>
                    )}
                  </div>
                </div>
              ) : null}

              <div className="grid gap-5">
                <label className="block text-sm font-semibold text-[var(--text-secondary)]">
                  Client Name*
                  <input
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    required
                    className="mt-2 h-11 w-full rounded-lg border border-[var(--border)] px-3 text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)]"
                  />
                </label>
                <label className="block text-sm font-semibold text-[var(--text-secondary)]">
                  Client Email{selectedSource === "manual" || selectedSource === "gmail" ? "*" : ""}
                  <input
                    type="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    required={selectedSource === "manual" || selectedSource === "gmail"}
                    placeholder={selectedSource === "slack" || selectedSource === "notion" ? "Optional" : ""}
                    className="mt-2 h-11 w-full rounded-lg border border-[var(--border)] px-3 text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)]"
                  />
                </label>
                {selectedSource === "manual" ? (
                  <label className="block text-sm font-semibold text-[var(--text-secondary)]">
                    WhatsApp Number
                    <input
                      value={whatsappNumber}
                      onChange={(event) => setWhatsappNumber(event.target.value)}
                      placeholder="Optional"
                      className="mt-2 h-11 w-full rounded-lg border border-[var(--border)] px-3 text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)]"
                    />
                  </label>
                ) : null}
                {selectedSource === "slack" && slackId ? (
                  <div className="rounded-lg bg-[var(--bg-secondary)] px-3 py-2 text-xs font-medium text-[var(--text-secondary)]">
                    Slack ID linked: {slackId}
                  </div>
                ) : null}
                {selectedSource === "notion" && notionPageId ? (
                  <div className="rounded-lg bg-[var(--bg-secondary)] px-3 py-2 text-xs font-medium text-[var(--text-secondary)]">
                    Notion page linked: {notionPageId}
                  </div>
                ) : null}
              </div>

              {error ? (
                <div className="mt-5 rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--danger)] bg-[var(--danger-light)] p-4 text-sm text-[var(--danger)]">
                  {error}
                </div>
              ) : null}
            </div>

            <div className="border-t border-[var(--border)] p-6">
              <button
                type="submit"
                disabled={progress !== "idle"}
                className="h-11 w-full rounded-lg bg-[var(--accent)] text-sm font-semibold text-white transition hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
              >
                Add Client
              </button>
            </div>
          </form>
        )}
      </aside>
    </div>
  );
}
