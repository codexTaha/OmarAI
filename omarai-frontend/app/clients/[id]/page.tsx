"use client";

import { ArrowLeft, Loader2, RefreshCw, Send, Sparkles } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";

import { ChatHistoryItem, Client, getClient, reconstructContext, sendChat, syncConnector, syncGmail } from "@/lib/api";

type ChatMessage = ChatHistoryItem;

function Avatar({ name }: { name: string }): JSX.Element {
  return (
    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[var(--accent)] text-xl font-bold text-white">
      {name.charAt(0).toUpperCase()}
    </div>
  );
}

function ContextSummary({ summary }: { summary: string | null }): JSX.Element {
  if (!summary) {
    return (
      <div className="flex min-h-[360px] items-center justify-center rounded-xl border border-dashed border-[var(--border)] bg-white p-8 text-center">
        <div>
          <Sparkles className="mx-auto mb-4 text-[var(--accent)]" size={40} />
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">No context yet</h2>
          <p className="mt-2 text-sm text-[var(--text-muted)]">Run &apos;Reconstruct Context&apos; to analyze connected data</p>
        </div>
      </div>
    );
  }

  const chunks = summary.split(/^(## .+)$/gm).filter((part) => part.trim());
  return (
    <div className="rounded-xl border border-[var(--border)] bg-white p-6 shadow-[var(--shadow-sm)]">
      <div className="grid gap-4">
        {chunks.map((part, index) => {
          if (part.startsWith("## ")) {
            return (
              <h2 key={`${part}-${index}`} className="pt-2 text-base font-bold text-[var(--accent)]">
                {part.replace("## ", "")}
              </h2>
            );
          }
          return (
            <p key={`${index}-${part.slice(0, 12)}`} className="whitespace-pre-line text-sm leading-7 text-[var(--text-secondary)]">
              {part.trim()}
            </p>
          );
        })}
      </div>
    </div>
  );
}

function SyncStatus({ client }: { client: Client }): JSX.Element {
  const status = client.sync_status || "not_synced";
  const className =
    status === "synced"
      ? "bg-[var(--success-light)] text-[var(--success)]"
      : status === "error"
        ? "bg-[var(--danger-light)] text-[var(--danger)]"
        : status === "syncing"
          ? "bg-[var(--warning-light)] text-[#d97706]"
          : "bg-[var(--bg-tertiary)] text-[var(--text-secondary)]";

  return (
    <div className="mt-3 flex flex-wrap items-center gap-2">
      <span className={`rounded-md px-2.5 py-1 text-xs font-bold ${className}`}>
        {status === "not_synced" ? "Not synced" : status}
      </span>
      <span className="text-xs text-[var(--text-muted)]">
        {client.email_count} stored emails
        {client.last_synced_at ? ` · Last sync ${new Date(client.last_synced_at).toLocaleString()}` : ""}
      </span>
    </div>
  );
}

function TypingIndicator(): JSX.Element {
  return (
    <div className="flex max-w-[75%] items-center gap-1 rounded-2xl bg-[var(--bg-tertiary)] px-4 py-3">
      <span className="typing-dot h-2 w-2 rounded-full bg-[var(--text-muted)]" />
      <span className="typing-dot h-2 w-2 rounded-full bg-[var(--text-muted)] [animation-delay:120ms]" />
      <span className="typing-dot h-2 w-2 rounded-full bg-[var(--text-muted)] [animation-delay:240ms]" />
    </div>
  );
}

function ChatBubble({ message }: { message: ChatMessage }): JSX.Element {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={[
          "max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-6",
          isUser
            ? "rounded-br-md bg-[var(--accent)] text-white"
            : "rounded-bl-md bg-[var(--bg-tertiary)] text-[var(--text-primary)]",
        ].join(" ")}
      >
        {message.content}
      </div>
    </div>
  );
}

function ChatPanel({
  clientId,
  messages,
  setMessages,
}: {
  clientId: string;
  messages: ChatMessage[];
  setMessages: (updater: (current: ChatMessage[]) => ChatMessage[]) => void;
}): JSX.Element {
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  async function submitQuestion(question: string): Promise<void> {
    const trimmed = question.trim();
    if (!trimmed || thinking) {
      return;
    }

    const history = messages;
    setInput("");
    setError(null);
    setMessages((current) => [...current, { role: "user", content: trimmed }]);
    setThinking(true);
    try {
      const response = await sendChat(clientId, trimmed, history);
      setMessages((current) => [...current, { role: "assistant", content: response.answer }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI chat failed.");
    } finally {
      setThinking(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>): void {
    if (event.key === "Enter") {
      event.preventDefault();
      void submitQuestion(input);
    }
  }

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, thinking]);

  const empty = messages.length === 0;

  return (
    <aside className="lg:sticky lg:top-24">
      <div className="mb-3 flex items-center gap-2">
        <Sparkles size={18} className="text-[var(--accent)]" />
        <h2 className="text-lg font-semibold text-[var(--text-primary)]">Ask AI</h2>
      </div>
      <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-white shadow-[var(--shadow-sm)]">
        <div ref={scrollRef} className="h-[calc(100vh-260px)] min-h-[420px] overflow-y-auto p-5">
          {empty ? (
            <div className="flex h-full items-center justify-center text-center">
              <div>
                <Sparkles className="mx-auto mb-4 text-[var(--accent)]" size={42} />
                <h3 className="font-semibold text-[var(--text-primary)]">Ask me anything about this client</h3>
                <p className="mt-2 text-sm text-[var(--text-muted)]">I can answer from context summaries and recent emails.</p>
              </div>
            </div>
          ) : (
            <div className="grid gap-4">
              {messages.map((message, index) => (
                <ChatBubble key={`${message.role}-${index}-${message.content.slice(0, 10)}`} message={message} />
              ))}
              {thinking ? <TypingIndicator /> : null}
            </div>
          )}
        </div>
        {error ? <div className="border-t border-[var(--border)] bg-[var(--danger-light)] px-4 py-3 text-sm text-[var(--danger)]">{error}</div> : null}
        <div className="border-t border-[var(--border)] p-4">
          <div className="flex gap-2">
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about this client..."
              className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 text-sm text-[var(--text-primary)]"
            />
            <button
              type="button"
              onClick={() => void submitQuestion(input)}
              disabled={thinking || !input.trim()}
              className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)]"
              aria-label="Ask"
            >
              <Send size={17} />
            </button>
          </div>
          {empty ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {["What's overdue?", "Summarize last contact", "What was agreed?"].map((question) => (
                <button
                  key={question}
                  type="button"
                  onClick={() => void submitQuestion(question)}
                  className="rounded-full border border-[var(--border)] bg-white px-3 py-1.5 text-xs font-semibold text-[var(--text-secondary)] hover:border-[var(--accent)] hover:bg-[var(--accent-light)] hover:text-[var(--accent)]"
                >
                  {question}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </div>
    </aside>
  );
}

export default function ClientDetailPage(): JSX.Element {
  const params = useParams<{ id: string }>();
  const clientId = params.id;
  const [client, setClient] = useState<Client | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const loadClient = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      setClient(await getClient(clientId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load client.");
    } finally {
      setLoading(false);
    }
  }, [clientId]);

  async function handleReconstruct(): Promise<void> {
    if (!client) return;
    setAnalyzing(true);
    setError(null);
    try {
      const result = await reconstructContext(client.id, client.name);
      setClient({ ...client, context_summary: result.summary });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reconstruct context.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleSync(): Promise<void> {
    if (!client) return;
    setSyncing(true);
    setError(null);
    try {
      if (client.email) {
        await syncGmail(client.id);
      } else if (client.source === "slack") {
        await syncConnector("slack");
      } else if (client.source === "notion") {
        await syncConnector("notion");
      } else {
        throw new Error("This client needs an email or connected source before syncing.");
      }
      setClient(await getClient(client.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sync Gmail for this client.");
    } finally {
      setSyncing(false);
    }
  }

  useEffect(() => {
    void loadClient();
  }, [loadClient]);

  return (
    <div>
      <div className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[var(--border)] bg-white px-8">
        <Link href="/clients" className="flex items-center gap-2 text-sm font-semibold text-[var(--text-secondary)] hover:text-[var(--accent)]">
          <ArrowLeft size={16} />
          Clients
        </Link>
        {client ? (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleSync}
              disabled={syncing}
              className="flex h-10 items-center gap-2 rounded-lg border border-[var(--border)] bg-white px-4 text-sm font-semibold text-[var(--text-secondary)] hover:bg-[var(--bg-secondary)] disabled:opacity-60"
            >
              <RefreshCw size={16} className={syncing ? "animate-spin" : ""} />
              {syncing ? "Syncing..." : "Sync Now"}
            </button>
            <button
              type="button"
              onClick={handleReconstruct}
              disabled={analyzing}
              className="flex h-10 items-center gap-2 rounded-lg bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:bg-[var(--accent-hover)] disabled:opacity-60"
            >
              {analyzing ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
              {analyzing ? "Analyzing with AI..." : "Reconstruct Context"}
            </button>
          </div>
        ) : null}
      </div>

      <div className="grid gap-6 p-8 xl:grid-cols-[minmax(0,3fr)_minmax(360px,2fr)]">
        <section>
          {loading ? (
            <div className="grid gap-5">
              <div className="skeleton h-24 rounded-xl" />
              <div className="skeleton h-[520px] rounded-xl" />
            </div>
          ) : client ? (
            <>
              <div className="mb-6 flex items-center gap-4 rounded-xl border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-sm)]">
                <Avatar name={client.name} />
                <div className="min-w-0">
                  <h1 className="truncate text-2xl font-semibold text-[var(--text-primary)]">{client.name}</h1>
                  <p className="mt-1 truncate text-sm text-[var(--text-muted)]">{client.email || `${client.source || "Imported"} contact`}</p>
                  <SyncStatus client={client} />
                </div>
              </div>
              {error ? (
                <div className="mb-5 rounded-xl border border-l-4 border-[var(--border)] border-l-[var(--danger)] bg-white p-4 text-sm text-[var(--danger)] shadow-[var(--shadow-sm)]">
                  {error}
                </div>
              ) : null}
              <ContextSummary summary={client.context_summary} />
            </>
          ) : (
            <div className="rounded-xl border border-[var(--border)] bg-white p-6 text-[var(--text-secondary)] shadow-[var(--shadow-sm)]">
              Client not found.
            </div>
          )}
        </section>

        <ChatPanel clientId={clientId} messages={messages} setMessages={setMessages} />
      </div>
    </div>
  );
}
