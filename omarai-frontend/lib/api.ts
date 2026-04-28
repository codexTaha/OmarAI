export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

export type Urgency = 'HIGH' | 'MEDIUM' | 'LOW';

export type User = {
  id: string;
  email: string;
  name: string | null;
  picture: string | null;
  workspace_id: string;
  gmail_connected: boolean;
};

export type Workspace = {
  id: string;
  owner_email: string;
  gmail_status: 'not_connected' | 'connected' | string;
  client_count: number;
};

export type Client = {
  id: string;
  name: string;
  email: string | null;
  whatsapp_number: string | null;
  source: 'manual' | 'gmail' | 'slack' | 'notion' | string | null;
  slack_id: string | null;
  notion_page_id: string | null;
  context_summary: string | null;
  sync_status: 'not_synced' | 'syncing' | 'synced' | 'error' | string;
  last_synced_at: string | null;
  email_count: number;
  created_at: string;
};

export type ClientCreatePayload = {
  name: string;
  email?: string | null;
  whatsapp_number?: string | null;
  source?: 'manual' | 'gmail' | 'slack' | 'notion' | string;
  slack_id?: string | null;
  notion_page_id?: string | null;
};

export type ConnectorStatus = {
  id: 'gmail' | 'notion' | 'slack' | 'calendar' | 'drive' | string;
  name: string;
  icon: string;
  description: string;
  auth_type: 'google_oauth' | 'oauth2';
  scopes: string[];
  status: 'not_connected' | 'connected' | 'syncing' | 'error';
  connected_at: string | null;
  available: boolean;
  setup_message: string | null;
  extra: Record<string, unknown>;
};

export type ContactSuggestion = {
  source: 'gmail' | 'slack' | 'notion';
  name: string | null;
  email: string | null;
  slack_id?: string | null;
  notion_page_id?: string | null;
};

export type ContactResult = {
  contacts: ContactSuggestion[];
  sources_used: string[];
};

export type TriageAction = {
  client: string;
  action: string;
  reason: string;
  urgency: Urgency;
  follow_up_date?: string;
  draft_message: string;
};

export type OverdueInvoice = {
  client: string;
  amount: string;
  days_overdue: number;
  follow_up_date?: string;
  chase_draft: string;
};

export type MissedBilling = {
  client_id: string;
  client: string;
  milestone: string;
  suggested_amount: string;
};

export type TriageResult = {
  priority_actions: TriageAction[];
  overdue_invoices: OverdueInvoice[];
  missed_billings: MissedBilling[];
  today_summary: string;
};

export type ChatHistoryItem = {
  role: 'user' | 'assistant';
  content: string;
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed with ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      message = payload.detail || message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export function googleLoginUrl(): string {
  return `${API_BASE}/auth/google/start`;
}

export function getMe(): Promise<User> {
  return request<User>('/auth/me');
}

export function logout(): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>('/auth/logout', { method: 'POST' });
}

export function getWorkspace(): Promise<Workspace> {
  return request<Workspace>('/workspaces/current');
}

export function connectGmail(): Promise<{ auth_url: string }> {
  return startConnector('gmail');
}

export function getConnectors(): Promise<ConnectorStatus[]> {
  return request<ConnectorStatus[]>('/connectors');
}

export function getContacts(): Promise<ContactResult> {
  return request<ContactResult>('/connectors/contacts');
}

export function startConnector(connectorId: string): Promise<{ auth_url: string }> {
  return request<{ auth_url: string }>(`/connectors/${connectorId}/connect`);
}

export function syncConnector(connectorId: string): Promise<{ synced: boolean; records: number }> {
  return request<{ synced: boolean; records: number }>(`/connectors/${connectorId}/sync`, { method: 'POST' });
}

export function disconnectConnector(connectorId: string): Promise<{ disconnected: boolean }> {
  return request<{ disconnected: boolean }>(`/connectors/${connectorId}`, { method: 'DELETE' });
}

export function setDriveFolder(folderId: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>('/connectors/drive/set-folder', {
    method: 'POST',
    body: JSON.stringify({ folder_id: folderId }),
  });
}

export function getTriage(): Promise<TriageResult> {
  return request<TriageResult>('/triage');
}

export function refreshTriage(): Promise<TriageResult> {
  return request<TriageResult>('/triage/refresh', { method: 'POST' });
}

export function getClients(): Promise<Client[]> {
  return request<Client[]>('/clients');
}

export function createClient(data: ClientCreatePayload): Promise<Client> {
  return request<Client>('/clients', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export function getClient(id: string): Promise<Client> {
  return request<Client>(`/clients/${id}`);
}

export function syncGmail(clientId: string, maxResults = 100): Promise<{ ingested: number; client_id: string }> {
  return request<{ ingested: number; client_id: string }>('/gmail/sync', {
    method: 'POST',
    body: JSON.stringify({ client_id: clientId, max_results: maxResults }),
  });
}

export function ingestGmail(clientId: string): Promise<{ ingested: number; client_id: string }> {
  return syncGmail(clientId);
}

export function reconstructContext(clientId: string, clientName: string): Promise<{ summary: string }> {
  void clientName;
  return request<{ client_id: string; summary: string }>(`/clients/${clientId}/context`, {
    method: 'POST',
  }).then(({ summary }) => ({ summary }));
}

export function sendEmail(to: string, subject: string, body: string): Promise<{ sent: boolean }> {
  return request<{ sent: boolean }>('/send-email', {
    method: 'POST',
    body: JSON.stringify({ to, subject, body }),
  });
}

export function sendChat(
  clientId: string,
  question: string,
  history: ChatHistoryItem[],
): Promise<{ answer: string }> {
  return request<{ answer: string }>(`/clients/${clientId}/chat`, {
    method: 'POST',
    body: JSON.stringify({ question, chat_history: history }),
  });
}

export function generateInvoice(
  clientId: string,
  milestone: string,
  amount: string,
  clientName: string,
  clientEmail: string,
): Promise<{ invoice_html: string }> {
  return request<{ invoice_html: string }>(`/clients/${clientId}/generate-invoice`, {
    method: 'POST',
    body: JSON.stringify({
      milestone,
      amount,
      client_name: clientName,
      client_email: clientEmail,
    }),
  });
}

export function seedDemoData(): Promise<{ seeded: boolean }> {
  return request<{ seeded: boolean }>('/demo/seed', { method: 'POST' });
}
