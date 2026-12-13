import React, { useEffect, useState } from 'react';
import { Check, X, Save, Trash2 } from 'lucide-react';
import { api, AuthState, formatTimeAgo } from '../lib/api';
import { CommentItem } from '../lib/types';

interface AIResponsesProps {
  auth: AuthState;
  activeOrgId: number | null;
}

export const AIResponses: React.FC<AIResponsesProps> = ({ auth, activeOrgId }) => {
  const [statusFilter, setStatusFilter] = useState('all');
  const [items, setItems] = useState<CommentItem[]>([]);
  const [edits, setEdits] = useState<Record<number, string>>({});
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const qp = new URLSearchParams({ limit: '50' });
      if (statusFilter !== 'all') qp.set('status', statusFilter);
      if (activeOrgId !== null) qp.set('organization_id', String(activeOrgId));
      const data = await api.get<CommentItem[]>(`/responses?${qp.toString()}`, auth);
      setItems(data);
      const nextEdits: Record<number, string> = {};
      data.forEach((d) => { nextEdits[d.id] = d.content; });
      setEdits(nextEdits);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load AI responses');
    }
  };

  useEffect(() => {
    load();
  }, [activeOrgId, statusFilter]);

  const updateItem = async (id: number, status?: 'published' | 'rejected') => {
    try {
      await api.patch(`/comments/${id}`, { content: edits[id], ...(status ? { status } : {}) }, auth);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed');
    }
  };

  const deleteItem = async (id: number) => {
    try {
      await api.del(`/comments/${id}`, auth);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  return (
    <div className="space-y-4">
      <div className="max-w-xs">
        <label className="block text-[11px] font-semibold text-slate-500 mb-1">Filter Responses</label>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
        >
          {['all', 'draft', 'published', 'rejected'].map((s) => (
            <option key={s} value={s}>{s.toUpperCase()}</option>
          ))}
        </select>
      </div>

      {error && (
        <div className="px-4 py-2.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs">{error}</div>
      )}

      {items.length === 0 ? (
        <div className="p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] text-center text-sm text-slate-500">
          No AI responses found for this filter.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((r) => (
            <div
              key={r.id}
              className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <strong>{r.company_name}</strong> <span className="text-slate-500">on "{r.post_title}"</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full font-semibold bg-blue-500/12 text-blue-500">
                    {r.status.toUpperCase()}
                  </span>
                  <span className="text-slate-500">{formatTimeAgo(r.created_at)}</span>
                </div>
              </div>

              <textarea
                rows={2}
                value={edits[r.id] ?? r.content}
                onChange={(e) => setEdits((p) => ({ ...p, [r.id]: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
              />

              <div className="flex flex-wrap gap-2">
                {r.status !== 'published' && (
                  <button
                    onClick={() => updateItem(r.id, 'published')}
                    className="px-3 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-semibold flex items-center gap-1 cursor-pointer"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve & Publish
                  </button>
                )}
                <button
                  onClick={() => updateItem(r.id)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-[#263244] text-xs font-semibold flex items-center gap-1 cursor-pointer"
                >
                  <Save className="w-3.5 h-3.5" /> Save Edit
                </button>
                {r.status !== 'rejected' && (
                  <button
                    onClick={() => updateItem(r.id, 'rejected')}
                    className="px-3 py-1.5 rounded-xl border border-amber-500/35 text-amber-500 text-xs font-semibold flex items-center gap-1 cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                )}
                <button
                  onClick={() => deleteItem(r.id)}
                  className="ml-auto px-3 py-1.5 rounded-xl border border-red-500/30 text-red-500 text-xs font-semibold flex items-center gap-1 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
