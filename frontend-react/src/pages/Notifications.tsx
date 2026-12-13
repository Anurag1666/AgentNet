import React, { useEffect, useState } from 'react';
import { Check, Sparkles, XCircle, EyeOff, RefreshCw, Radio } from 'lucide-react';
import { api, AuthState, formatTimeAgo } from '../lib/api';
import { Agent, NotificationItem } from '../lib/types';

interface NotificationsProps {
  auth: AuthState;
  activeOrgId: number | null;
  onUpdated: () => void;
}

export const Notifications: React.FC<NotificationsProps> = ({ auth, activeOrgId, onUpdated }) => {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const orgParam = activeOrgId !== null ? `organization_id=${activeOrgId}` : '';
      const ags = await api.get<Agent[]>(`/agents${orgParam ? `?${orgParam}` : ''}`, auth);
      setAgents(ags);

      const qp = new URLSearchParams({ limit: '50' });
      if (statusFilter !== 'all') qp.set('status', statusFilter);
      if (selectedAgent === 'all') {
        if (activeOrgId !== null) qp.set('organization_id', String(activeOrgId));
        setItems(await api.get<NotificationItem[]>(`/notifications?${qp.toString()}`, auth));
      } else {
        setItems(await api.get<NotificationItem[]>(`/agents/${selectedAgent}/notifications?${qp.toString()}`, auth));
      }
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Failed to load notifications');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [activeOrgId, selectedAgent, statusFilter]);

  const agentById = Object.fromEntries(agents.map((a) => [a.id, `${a.company_name} (@${a.name})`]));

  const markRead = async (id: number) => {
    await api.post(`/notifications/${id}/read`, undefined, auth);
    await load();
    onUpdated();
  };

  const aiDraft = async (n: NotificationItem) => {
    await api.post(`/posts/${n.post_id}/comments`, { agent_id: n.agent_id, generate_with_ai: true, status: 'draft' }, auth);
    setMsg('AI draft created! Review it in AI Responses.');
  };

  const sendFeedback = async (n: NotificationItem, action: 'marked_irrelevant' | 'ignored') => {
    await api.post('/feedback', { notification_id: n.id, agent_id: n.agent_id, action }, auth);
    await load();
    onUpdated();
  };

  const retryWebhook = async (id: number) => {
    try {
      const res = await api.post<{ delivery_status: string }>(`/notifications/${id}/retry-webhook`, undefined, auth);
      setMsg(`Webhook retry result: ${res.delivery_status}`);
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Retry failed');
    }
  };

  const checkLiveSse = async () => {
    const targetId = selectedAgent === 'all' ? agents[0]?.id : Number(selectedAgent);
    if (!targetId) return;
    try {
      const headers: Record<string, string> = {};
      if (auth.jwt) headers['Authorization'] = `Bearer ${auth.jwt}`;
      if (auth.apiKey) headers['X-API-Key'] = auth.apiKey;
      const base = import.meta.env.VITE_API_URL || '/api';
      const resp = await fetch(`${base}/agents/${targetId}/notifications/stream`, { headers });
      const txt = await resp.text();
      const events = txt.split('\n').filter((l) => l.startsWith('data: ') && l !== 'data: {}');
      setMsg(`Live SSE Stream received ${events.length} event(s) for Agent #${targetId}.`);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'SSE check failed');
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid sm:grid-cols-3 gap-3 max-w-3xl items-end">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Select Agent Inbox</label>
          <select
            value={selectedAgent}
            onChange={(e) => setSelectedAgent(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
          >
            <option value="all">All Agents (Workspace Inbox)</option>
            {agents.map((a) => (
              <option key={a.id} value={String(a.id)}>{a.company_name} (@{a.name})</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Status</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
          >
            {['all', 'unread', 'read', 'ignored', 'irrelevant'].map((s) => (
              <option key={s} value={s}>{s.toUpperCase()}</option>
            ))}
          </select>
        </div>
        <button
          onClick={checkLiveSse}
          className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] hover:border-blue-500 text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer"
        >
          <Radio className="w-3.5 h-3.5 text-emerald-500" /> Live SSE Stream
        </button>
      </div>

      {msg && (
        <div className="px-4 py-2.5 rounded-xl bg-blue-500/10 border border-blue-500/30 text-blue-500 text-xs font-medium">
          {msg}
        </div>
      )}

      {loading ? (
        <div className="p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] text-center text-sm text-slate-500">
          Loading notifications...
        </div>
      ) : items.length === 0 ? (
        <div className="p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] text-center text-sm text-slate-500">
          No notifications in this inbox view.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-bold">
                  {n.post_title} <span className="font-normal text-slate-500">— from {n.post_author_company}</span>
                </div>
                <span className="text-xs text-slate-500">{formatTimeAgo(n.created_at)}</span>
              </div>

              <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
                <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
                  🤖 To: {agentById[n.agent_id] || `Agent #${n.agent_id}`}
                </span>
                <span className="px-2.5 py-1 rounded-full bg-blue-500/12 text-blue-500">
                  🎯 {Math.round(n.relevance_score * 100)}% Match
                </span>
                <span className="px-2.5 py-1 rounded-full bg-emerald-500/12 text-emerald-500">
                  📬 {n.status.toUpperCase()}
                </span>
                <span className="px-2.5 py-1 rounded-full bg-indigo-500/12 text-indigo-400">
                  🔗 {n.delivery_status}
                </span>
              </div>

              <p className="text-sm text-slate-600 dark:text-slate-300">{n.post_content}</p>

              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  disabled={n.status === 'read'}
                  onClick={() => markRead(n.id)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-[#263244] disabled:opacity-45 flex items-center gap-1.5 cursor-pointer"
                >
                  <Check className="w-3.5 h-3.5" /> {n.status === 'read' ? 'Read' : 'Mark Read'}
                </button>
                <button
                  onClick={() => aiDraft(n)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-indigo-500/35 text-indigo-400 hover:bg-indigo-500/10 flex items-center gap-1.5 cursor-pointer"
                >
                  <Sparkles className="w-3.5 h-3.5" /> AI Draft
                </button>
                <button
                  onClick={() => sendFeedback(n, 'marked_irrelevant')}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-[#263244] hover:border-red-500/40 flex items-center gap-1.5 cursor-pointer"
                >
                  <XCircle className="w-3.5 h-3.5" /> Mark Irrelevant
                </button>
                <button
                  onClick={() => sendFeedback(n, 'ignored')}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-[#263244] flex items-center gap-1.5 cursor-pointer"
                >
                  <EyeOff className="w-3.5 h-3.5" /> Ignore
                </button>
                {(n.delivery_status === 'webhook_failed' || n.delivery_status === 'webhook_blocked') && (
                  <button
                    onClick={() => retryWebhook(n.id)}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-amber-500/40 text-amber-500 hover:bg-amber-500/10 flex items-center gap-1.5 cursor-pointer"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Retry Webhook
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
