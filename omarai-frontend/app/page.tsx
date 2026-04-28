"use client";

import {
  CheckCircle2,
  ChevronDown,
  CircleX,
  CalendarDays,
  FileText,
  Link2,
  RefreshCw,
  Send,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { AddClientPanel } from "@/components/AddClientPanel";
import { OnboardingFlow } from "@/components/OnboardingFlow";
import {
  Client,
  ConnectorStatus,
  MissedBilling,
  OverdueInvoice,
  TriageAction,
  TriageResult,
  Urgency,
  Workspace,
  connectGmail,
  generateInvoice,
  getClients,
  getConnectors,
  getTriage,
  getWorkspace,
  refreshTriage,
  seedDemoData,
} from "@/lib/api";

type Toast = {
  id: number;
  type: "success" | "error";
  message: string;
};

type EmailModal = {
  to: string;
  subject: string;
  body: string;
} | null;

const urgencyStyles: Record<Urgency, string> = {
  HIGH: "bg-[#fef2f2] text-[#dc2626]",
  MEDIUM: "bg-[#fffbeb] text-[#d97706]",
  LOW: "bg-[#ecfdf5] text-[#059669]",
};

function defaultFollowUpDate(urgency?: Urgency, value?: string): string {
  if (value && value.trim()) {
    return value;
  }
  return urgency === "HIGH" ? "Today" : "This week";
}

function followUpChipClass(value: string): string {
  const normalized = value.toLowerCase();
  if (normalized === "today") {
    return "bg-[var(--danger-light)] text-[#dc2626]";
  }
  if (normalized === "tomorrow") {
    return "bg-[var(--warning-light)] text-[#d97706]";
  }
  if (normalized === "this week") {
    return "bg-[var(--bg-tertiary)] text-[var(--text-secondary)]";
  }
  if (normalized === "next week") {
    return "bg-[#f1f5f9] text-[#334155]";
  }
  return "bg-[var(--accent-light)] text-[var(--accent)]";
}

function FollowUpChip({ value }: { value: string }): JSX.Element {
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-bold ${followUpChipClass(value)}`}>
      <CalendarDays size={13} />
      Follow up: {value}
    </span>
  );
}

function ToastStack({ toasts }: { toasts: Toast[] }): JSX.Element {
  return (
    <div className="fixed bottom-6 right-6 z-50 grid w-[340px] max-w-[calc(100vw-32px)] gap-3">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={[
            "toast-enter flex items-start gap-3 rounded-xl border bg-white p-4 shadow-[var(--shadow-lg)]",
            toast.type === "success"
              ? "border-l-4 border-l-[var(--success)]"
              : "border-l-4 border-l-[var(--danger)]",
          ].join(" ")}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="mt-0.5 text-[var(--success)]" size={18} />
          ) : (
            <CircleX className="mt-0.5 text-[var(--danger)]" size={18} />
          )}
          <p className="text-sm font-medium text-[var(--text-primary)]">{toast.message}</p>
        </div>
      ))}
    </div>
  );
}

function TopBar({ onRefresh, refreshing }: { onRefresh: () => void; refreshing: boolean }): JSX.Element {
  const today = useMemo(
    () =>
      new Intl.DateTimeFormat("en", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric",
      }).format(new Date()),
    [],
  );

  return (
    <div className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[var(--border)] bg-white px-8">
      <div>
        <h1 className="text-xl font-semibold text-[var(--text-primary)]">Good morning, Omar 👋</h1>
        <p className="text-sm text-[var(--text-muted)]">{today}</p>
      </div>
      <button
        type="button"
        onClick={onRefresh}
        disabled={refreshing}
        className="flex h-9 items-center gap-2 rounded-lg border border-[var(--border)] bg-white px-3 text-sm font-semibold text-[var(--text-secondary)] hover:border-[var(--border-hover)] hover:bg-[var(--bg-secondary)]"
      >
        <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} />
        Refresh
      </button>
    </div>
  );
}

function DashboardSkeleton(): JSX.Element {
  return (
    <div className="grid gap-6 p-8">
      <div className="skeleton h-40 rounded-xl" />
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="skeleton h-64 rounded-xl" />
        <div className="skeleton h-64 rounded-xl" />
        <div className="skeleton h-64 rounded-xl" />
      </div>
    </div>
  );
}

function BriefingCard({ summary }: { summary: string }): JSX.Element {
  return (
    <section className="rounded-xl border-l-4 border-l-[var(--accent)] bg-white p-6 shadow-[var(--shadow-sm)]">
      <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-[var(--accent)]">
        <Sparkles size={17} className="text-[var(--text-muted)]" />
        AI Briefing
      </div>
      <p className="text-lg leading-8 text-[var(--text-primary)]">{summary}</p>
    </section>
  );
}

function SectionTitle({
  title,
  count,
  tone = "accent",
}: {
  title: string;
  count: number;
  tone?: "accent" | "warning";
}): JSX.Element {
  return (
    <div className="mb-4 flex items-center gap-3">
      <h2 className="text-xl font-semibold text-[var(--text-primary)]">{title}</h2>
      <span
        className={[
          "rounded-full px-2.5 py-1 text-xs font-bold",
          tone === "warning"
            ? "bg-[var(--warning-light)] text-[var(--warning)]"
            : "bg-[var(--accent-light)] text-[var(--accent)]",
        ].join(" ")}
      >
        {count}
      </span>
    </div>
  );
}

function PriorityCard({
  action,
  onSend,
}: {
  action: TriageAction;
  onSend: (action: TriageAction) => void;
}): JSX.Element {
  const [open, setOpen] = useState(false);

  return (
    <article className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--border-hover)] hover:shadow-[var(--shadow-md)]">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-semibold text-[var(--text-primary)]">{action.client}</h3>
        <div className="flex flex-col items-end gap-2">
          <span className={`rounded-md px-2 py-1 text-xs font-bold ${urgencyStyles[action.urgency]}`}>
            {action.urgency}
          </span>
          <FollowUpChip value={defaultFollowUpDate(action.urgency, action.follow_up_date)} />
        </div>
      </div>
      <p className="my-3 text-sm leading-6 text-[var(--text-secondary)]">{action.action}</p>
      <p className="text-[13px] italic leading-5 text-[var(--text-muted)]">{action.reason}</p>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="mt-4 flex items-center gap-1 text-sm font-semibold text-[var(--accent)] hover:text-[var(--accent-hover)]"
      >
        View Draft
        <ChevronDown size={15} className={open ? "rotate-180 transition-transform" : "transition-transform"} />
      </button>
      <div
        className={[
          "overflow-hidden transition-[max-height,opacity] duration-200 ease-in-out",
          open ? "max-h-48 opacity-100" : "max-h-0 opacity-0",
        ].join(" ")}
      >
        <div>
          <textarea
            readOnly
            value={action.draft_message}
            className="mt-3 h-32 w-full resize-none rounded-lg border border-[var(--border)] bg-[var(--bg-secondary)] p-3 text-sm leading-6 text-[var(--text-secondary)]"
          />
        </div>
      </div>
      <button
        type="button"
        onClick={() => onSend(action)}
        className="mt-5 flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-[var(--accent)] text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
      >
        <Send size={15} />
        Copy Draft
      </button>
    </article>
  );
}

function InvoiceTable({
  invoices,
  onChase,
}: {
  invoices: OverdueInvoice[];
  onChase: (invoice: OverdueInvoice) => void;
}): JSX.Element {
  return (
    <section className="overflow-hidden rounded-xl border border-[var(--border)] bg-white shadow-[var(--shadow-sm)]">
      <table className="w-full min-w-[720px] border-collapse text-left">
        <thead>
          <tr className="bg-[var(--bg-tertiary)] text-[11px] uppercase tracking-wide text-[var(--text-muted)]">
            <th className="px-5 py-3 font-bold">Client</th>
            <th className="px-5 py-3 font-bold">Amount</th>
            <th className="px-5 py-3 font-bold">Days Overdue</th>
            <th className="px-5 py-3 font-bold">Follow-Up</th>
            <th className="px-5 py-3 font-bold">Action</th>
          </tr>
        </thead>
        <tbody>
          {invoices.length ? (
            invoices.map((invoice) => (
              <tr
                key={`${invoice.client}-${invoice.amount}`}
                className="border-t border-[var(--border)] transition-colors hover:bg-[var(--bg-secondary)]"
              >
                <td className="px-5 py-4 font-semibold text-[var(--text-primary)]">{invoice.client}</td>
                <td className="px-5 py-4 text-sm text-[var(--text-secondary)]">{invoice.amount}</td>
                <td
                  className={[
                    "px-5 py-4 text-sm font-bold",
                    invoice.days_overdue > 30 ? "text-[#dc2626]" : "text-[#d97706]",
                  ].join(" ")}
                >
                  {invoice.days_overdue}
                </td>
                <td className="px-5 py-4">
                  <FollowUpChip value={invoice.follow_up_date || (invoice.days_overdue > 30 ? "Today" : "This week")} />
                </td>
                <td className="px-5 py-4">
                  <button
                    type="button"
                    onClick={() => onChase(invoice)}
                    className="h-8 rounded-lg border border-[var(--danger)] px-3 text-sm font-semibold text-[var(--danger)] hover:bg-[var(--danger-light)]"
                  >
                    Copy Chase
                  </button>
                </td>
              </tr>
            ))
          ) : (
            <tr>
              <td colSpan={5} className="px-5 py-10 text-center text-sm text-[var(--text-muted)]">
                No overdue invoices found.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </section>
  );
}

function MissedBillingCard({
  item,
  client,
  onGenerate,
}: {
  item: MissedBilling;
  client?: Client;
  onGenerate: (item: MissedBilling, amount: string, client?: Client) => void;
}): JSX.Element {
  const [showInput, setShowInput] = useState(false);
  const [amount, setAmount] = useState(
    item.suggested_amount && !/tbd|unknown/i.test(item.suggested_amount)
      ? item.suggested_amount.replace(/^PKR\s*/i, "")
      : "",
  );
  const [loading, setLoading] = useState(false);

  async function handleGenerate(): Promise<void> {
    setLoading(true);
    await onGenerate(item, amount, client);
    setLoading(false);
  }

  return (
    <article className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h3 className="font-semibold text-[var(--text-primary)]">{item.client}</h3>
          <p className="mt-1 text-sm leading-6 text-[var(--text-secondary)]">{item.milestone}</p>
        </div>
        <span className="shrink-0 rounded-md bg-[var(--accent-light)] px-2.5 py-1 text-xs font-bold text-[var(--accent)]">
          {item.suggested_amount || "TBD"}
        </span>
      </div>
      {showInput ? (
        <div className="mb-3 flex gap-2">
          <input
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            placeholder="Amount"
            className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 text-sm"
          />
          <button
            type="button"
            disabled={loading || !amount.trim()}
            onClick={handleGenerate}
            className="h-10 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
          >
            {loading ? "Generating..." : "Create Invoice"}
          </button>
        </div>
      ) : null}
      <button
        type="button"
        onClick={() => setShowInput(true)}
        className="h-9 w-full rounded-lg bg-[var(--accent)] text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
      >
        Generate Invoice →
      </button>
    </article>
  );
}

function EmailModal({
  data,
  onClose,
  onConfirm,
}: {
  data: EmailModal;
  onClose: () => void;
  onConfirm: (data: NonNullable<EmailModal>) => Promise<void>;
}): JSX.Element | null {
  const [form, setForm] = useState(data);
  const [sending, setSending] = useState(false);

  useEffect(() => setForm(data), [data]);

  if (!form) {
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!form) return;
    setSending(true);
    await onConfirm(form);
    setSending(false);
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <form onSubmit={handleSubmit} className="w-full max-w-2xl rounded-xl bg-white p-6 shadow-[var(--shadow-lg)]">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">Email Draft</h2>
          <button type="button" onClick={onClose} className="text-sm font-semibold text-[var(--text-muted)] hover:text-[var(--text-primary)]">
            Close
          </button>
        </div>
        <label className="mb-3 block text-sm font-medium text-[var(--text-secondary)]">
          To
          <input
            value={form.to}
            onChange={(event) => setForm({ ...form, to: event.target.value })}
            required
            className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-[var(--text-primary)]"
          />
        </label>
        <label className="mb-3 block text-sm font-medium text-[var(--text-secondary)]">
          Subject
          <input
            value={form.subject}
            onChange={(event) => setForm({ ...form, subject: event.target.value })}
            required
            className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-[var(--text-primary)]"
          />
        </label>
        <label className="mb-5 block text-sm font-medium text-[var(--text-secondary)]">
          Message
          <textarea
            value={form.body}
            onChange={(event) => setForm({ ...form, body: event.target.value })}
            required
            className="mt-1 h-56 w-full resize-none rounded-lg border border-[var(--border)] p-3 leading-6 text-[var(--text-primary)]"
          />
        </label>
        <div className="flex justify-end gap-3">
          <button type="button" onClick={onClose} className="h-10 rounded-lg border border-[var(--border)] px-4 text-sm font-semibold">
            Cancel
          </button>
          <button
            type="submit"
            disabled={sending}
            className="h-10 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
          >
            {sending ? "Copying..." : "Copy Draft"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default function Dashboard(): JSX.Element {
  const [triage, setTriage] = useState<TriageResult | null>(null);
  const [clients, setClients] = useState<Client[]>([]);
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [emailModal, setEmailModal] = useState<EmailModal>(null);
  const [addClientOpen, setAddClientOpen] = useState(false);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const clientsByName = useMemo(() => {
    const map = new Map<string, Client>();
    clients.forEach((client) => map.set(client.name, client));
    return map;
  }, [clients]);

  const clientsById = useMemo(() => {
    const map = new Map<string, Client>();
    clients.forEach((client) => map.set(client.id, client));
    return map;
  }, [clients]);

  const showToast = useCallback((type: Toast["type"], message: string): void => {
    const id = Date.now();
    setToasts((current) => [...current, { id, type, message }]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((toast) => toast.id !== id));
    }, 4000);
  }, []);

  const loadData = useCallback(async (): Promise<void> => {
    setLoading(true);
    try {
      const [triageResult, clientResult, connectorResult, workspaceResult] = await Promise.all([
        getTriage(),
        getClients(),
        getConnectors(),
        getWorkspace(),
      ]);
      setTriage(triageResult);
      setClients(clientResult);
      setConnectors(connectorResult);
      setWorkspace(workspaceResult);
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  async function handleRefresh(): Promise<void> {
    setRefreshing(true);
    try {
      setTriage(await refreshTriage());
      setClients(await getClients());
      setConnectors(await getConnectors());
      setWorkspace(await getWorkspace());
      showToast("success", "Triage refreshed.");
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Failed to refresh triage.");
    } finally {
      setRefreshing(false);
    }
  }

  async function handleLoadDemo(): Promise<void> {
    try {
      await seedDemoData();
      await loadData();
      showToast("success", "Demo data loaded.");
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Could not load demo data.");
      throw error;
    }
  }

  async function handleConnectGmail(): Promise<void> {
    try {
      const response = await connectGmail();
      window.location.href = response.auth_url;
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Could not start Gmail connection.");
    }
  }

  function openActionEmail(action: TriageAction): void {
    const client = clientsByName.get(action.client);
    setEmailModal({
      to: client?.email || "",
      subject: `Follow-up for ${action.client}`,
      body: action.draft_message,
    });
  }

  function openChaseEmail(invoice: OverdueInvoice): void {
    const client = clientsByName.get(invoice.client);
    setEmailModal({
      to: client?.email || "",
      subject: `Invoice follow-up for ${invoice.client}`,
      body: invoice.chase_draft,
    });
  }

  async function confirmEmail(data: NonNullable<EmailModal>): Promise<void> {
    try {
      await navigator.clipboard.writeText(`To: ${data.to}\nSubject: ${data.subject}\n\n${data.body}`);
      setEmailModal(null);
      showToast("success", "Draft copied. Paste it into Gmail to send.");
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Draft could not be copied.");
    }
  }

  async function handleGenerateInvoice(item: MissedBilling, amount: string, client?: Client): Promise<void> {
    const clientId = item.client_id || client?.id;
    if (!clientId || !client) {
      showToast("error", `Could not find client record for ${item.client}.`);
      return;
    }
    if (!client.email) {
      showToast("error", `Add an email for ${client.name} before generating an invoice.`);
      return;
    }

    try {
      const result = await generateInvoice(clientId, item.milestone, amount, client.name, client.email);
      const invoiceWindow = window.open("", "_blank");
      if (invoiceWindow) {
        invoiceWindow.document.open();
        invoiceWindow.document.write(result.invoice_html);
        invoiceWindow.document.close();
      }
      showToast("success", "Invoice generated.");
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "Invoice generation failed.");
    }
  }

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const unconnectedApps = connectors.filter((connector) => connector.available && connector.status !== "connected");

  return (
    <>
      <TopBar onRefresh={handleRefresh} refreshing={refreshing} />
      {loading || !triage ? (
        <DashboardSkeleton />
      ) : clients.length === 0 ? (
        <OnboardingFlow
          onAddFirstClient={() => setAddClientOpen(true)}
          onConnectGmail={handleConnectGmail}
          onLoadDemo={handleLoadDemo}
          gmailConnected={workspace?.gmail_status === "connected"}
        />
      ) : (
        <div className="grid gap-8 p-8">
          {unconnectedApps.length ? (
            <div className="rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <Link2 className="mt-1 text-[var(--accent)]" size={20} />
                  <div>
                    <h2 className="font-semibold text-[var(--text-primary)]">
                      You have {unconnectedApps.length} app{unconnectedApps.length === 1 ? "" : "s"} not connected.
                    </h2>
                    <p className="mt-1 text-sm text-[var(--text-secondary)]">Connect them to get better insights across email, docs, meetings, and team messages.</p>
                  </div>
                </div>
                <Link
                  href="/settings/connections"
                  className="flex h-10 items-center rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)]"
                >
                  Manage connections
                </Link>
              </div>
            </div>
          ) : null}
          <BriefingCard summary={triage.today_summary} />

          <section>
            <SectionTitle title="Priority Actions" count={triage.priority_actions.length} />
            <div className="grid gap-5 lg:grid-cols-3">
              {triage.priority_actions.map((action) => (
                <PriorityCard key={`${action.client}-${action.action}`} action={action} onSend={openActionEmail} />
              ))}
            </div>
          </section>

          <section>
            <div className="mb-4 flex items-center gap-3">
              <FileText size={22} className="text-[var(--danger)]" />
              <h2 className="text-xl font-semibold text-[var(--text-primary)]">Overdue Invoices</h2>
            </div>
            <div className="overflow-x-auto">
              <InvoiceTable invoices={triage.overdue_invoices} onChase={openChaseEmail} />
            </div>
          </section>

          <section>
            <SectionTitle title="Missed Billings" count={triage.missed_billings.length} tone="warning" />
            <div className="grid gap-5 lg:grid-cols-2">
              {triage.missed_billings.map((item) => (
                <MissedBillingCard
                  key={`${item.client}-${item.milestone}`}
                  item={item}
                  client={clientsById.get(item.client_id) || clientsByName.get(item.client)}
                  onGenerate={handleGenerateInvoice}
                />
              ))}
            </div>
          </section>
        </div>
      )}

      <EmailModal data={emailModal} onClose={() => setEmailModal(null)} onConfirm={confirmEmail} />
      <AddClientPanel open={addClientOpen} onClose={() => setAddClientOpen(false)} onComplete={loadData} />
      <ToastStack toasts={toasts} />
    </>
  );
}
