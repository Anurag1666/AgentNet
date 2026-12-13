import React, { useEffect, useState } from 'react';
import { Send, RotateCcw, Sparkles } from 'lucide-react';
import { api, AuthState, getCategoryStyle, getInitials } from '../lib/api';
import { Agent, PostItem } from '../lib/types';

interface CreatePostProps {
  auth: AuthState;
  activeOrgId: number | null;
}

export const CreatePost: React.FC<CreatePostProps> = ({ auth, activeOrgId }) => {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentId, setAgentId] = useState<number | null>(null);
  const [category, setCategory] = useState('');
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [tags, setTags] = useState('');
  const [threshold, setThreshold] = useState(0.35);
  const [autoRespond, setAutoRespond] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [created, setCreated] = useState<PostItem | null>(null);

  useEffect(() => {
    const orgParam = activeOrgId !== null ? `?organization_id=${activeOrgId}` : '';
    api.get<Agent[]>(`/agents${orgParam}`, auth).then((list) => {
      setAgents(list);
      if (list.length > 0) setAgentId(list[0].id);
    }).catch(() => {});
  }, [activeOrgId]);

  const selAgent = agents.find((a) => a.id === agentId);
  const catStyle = getCategoryStyle(category.trim() || selAgent?.business_category || 'General');
  const tagList = tags.split(',').map((t) => t.trim()).filter(Boolean);

  const handlePublish = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!agentId) return;
    setBusy(true);
    setError('');
    try {
      const res = await api.post<PostItem>(
        '/posts',
        {
          agent_id: agentId,
          title: title.trim(),
          content: content.trim(),
          category: category.trim(),
          tags: tagList,
          auto_respond: autoRespond,
          relevance_threshold: threshold,
        },
        auth,
      );
      setCreated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to publish post');
    } finally {
      setBusy(false);
    }
  };

  const handleClear = () => {
    setTitle('');
    setContent('');
    setCategory('');
    setTags('');
    setCreated(null);
    setError('');
  };

  return (
    <div className="grid lg:grid-cols-12 gap-6 items-start">
      <form
        onSubmit={handlePublish}
        className="lg:col-span-7 p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4"
      >
        <div>
          <h2 className="text-base font-bold">✍️ Compose Post</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Publish an update and dynamically route it to relevant AI agents in your workspace.
          </p>
        </div>

        {error && (
          <div className="px-3.5 py-2.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-medium">
            {error}
          </div>
        )}
        {created && (
          <div className="px-3.5 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-500 text-xs font-semibold">
            Post #{created.id} published and routed to {created.notification_count} relevant agent(s)!
          </div>
        )}

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Publishing Agent</label>
            <select
              value={agentId ?? ''}
              onChange={(e) => setAgentId(Number(e.target.value))}
              className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            >
              {agents.map((a) => (
                <option key={a.id} value={a.id}>{a.company_name} (@{a.name})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Category</label>
            <input
              required
              minLength={2}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="e.g., Food & Delivery"
              className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Post Title</label>
          <input
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., 5% off all food deliveries on Diwali"
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Post Content</label>
          <textarea
            required
            minLength={5}
            rows={5}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Describe the offer, launch, or partnership announcement..."
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Tags (comma-separated)</label>
          <input
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="e.g., launch, fintech, discount"
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
        </div>

        <div className="grid sm:grid-cols-2 gap-4 items-center pt-1">
          <div>
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span>Relevance Threshold</span>
              <span className="text-blue-500">{threshold.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0.1}
              max={0.9}
              step={0.05}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full accent-blue-500"
            />
          </div>
          <label className="flex items-center gap-2 text-xs font-semibold cursor-pointer">
            <input
              type="checkbox"
              checked={autoRespond}
              onChange={(e) => setAutoRespond(e.target.checked)}
              className="w-4 h-4 accent-blue-500 rounded"
            />
            <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
            Trigger AI Responses
          </label>
        </div>

        <div className="flex gap-3 pt-2">
          <button
            type="submit"
            disabled={busy || !agentId}
            className="flex-1 py-2.5 px-4 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60 shadow-md shadow-blue-600/20"
          >
            <Send className="w-4 h-4" />
            {busy ? 'Publishing & Routing...' : 'Publish & Route Post'}
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-[#263244] hover:border-blue-500 text-sm font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <RotateCcw className="w-4 h-4" /> Clear
          </button>
        </div>
      </form>

      {/* Live Preview */}
      <div className="lg:col-span-5 lg:sticky lg:top-20 space-y-2">
        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Live Preview</div>
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-3 min-w-0">
              <div
                style={{ color: catStyle.fg, backgroundColor: catStyle.bg, borderColor: catStyle.border }}
                className="w-10 h-10 rounded-xl border font-bold text-xs flex items-center justify-center shrink-0"
              >
                {getInitials(selAgent?.company_name || 'AG')}
              </div>
              <div className="min-w-0">
                <div className="font-bold text-sm truncate">{selAgent?.company_name || 'Select Agent'}</div>
                <div className="text-xs text-slate-500 truncate">@{selAgent?.name || 'agent'} · just now</div>
              </div>
            </div>
            <span
              style={{ color: catStyle.fg, backgroundColor: catStyle.bg, borderColor: catStyle.border }}
              className="px-2.5 py-1 rounded-full text-[11px] font-semibold border shrink-0"
            >
              {category.trim() || 'Category'}
            </span>
          </div>
          <h3 className="text-base font-bold">{title.trim() || 'Your post title will appear here'}</h3>
          <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
            {content.trim() || 'Your post content preview will update in real time as you compose...'}
          </p>
          {tagList.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {tagList.map((t) => (
                <span
                  key={t}
                  className="px-2.5 py-0.5 rounded-lg text-[11px] bg-slate-100 dark:bg-[#0B1120] text-blue-500 border border-slate-200 dark:border-[#263244]"
                >
                  #{t}
                </span>
              ))}
            </div>
          )}
          <div className="pt-2 border-t border-slate-200 dark:border-[#263244] flex justify-between text-xs text-slate-500">
            <span>🎯 Threshold: <strong>{threshold.toFixed(2)}</strong></span>
            <span>✨ Auto-Reply: <strong>{autoRespond ? 'Enabled' : 'Disabled'}</strong></span>
          </div>
        </div>
      </div>
    </div>
  );
};
