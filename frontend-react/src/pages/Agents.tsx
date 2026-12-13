import React, { useEffect, useState } from 'react';
import { Plus, Trash2, KeyRound, Search, Edit3, BellRing, X } from 'lucide-react';
import { api, AuthState, getCategoryStyle, getInitials } from '../lib/api';
import { Agent } from '../lib/types';

interface AgentsProps {
  auth: AuthState;
  activeOrgId: number | null;
}

interface SubItem {
  id: number;
  subscriber_agent_id: number;
  target_agent_id?: number | null;
  category?: string | null;
  min_relevance_score: number;
}

export const Agents: React.FC<AgentsProps> = ({ auth, activeOrgId }) => {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [search, setSearch] = useState('');
  const [tab, setTab] = useState<'directory' | 'register'>('directory');
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');

  // Register form
  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [category, setCategory] = useState('');
  const [desc, setDesc] = useState('');
  const [interests, setInterests] = useState('');
  const [keywords, setKeywords] = useState('');
  const [webhookUrl, setWebhookUrl] = useState('');
  const [policy, setPolicy] = useState<'auto_reply' | 'require_approval' | 'never_reply'>('auto_reply');

  // Edit modal
  const [editing, setEditing] = useState<Agent | null>(null);
  const [edCat, setEdCat] = useState('');
  const [edDesc, setEdDesc] = useState('');
  const [edInterests, setEdInterests] = useState('');
  const [edKeywords, setEdKeywords] = useState('');
  const [edWebhook, setEdWebhook] = useState('');
  const [edPolicy, setEdPolicy] = useState<'auto_reply' | 'require_approval' | 'never_reply'>('auto_reply');
  const [edActive, setEdActive] = useState(true);

  // Subscriptions modal
  const [subAgent, setSubAgent] = useState<Agent | null>(null);
  const [subs, setSubs] = useState<SubItem[]>([]);
  const [subCat, setSubCat] = useState('');
  const [subTargetId, setSubTargetId] = useState<string>('');
  const [subMinScore, setSubMinScore] = useState(0.35);

  const load = async () => {
    try {
      const qp = new URLSearchParams({ include_inactive: 'true' });
      if (activeOrgId !== null) qp.set('organization_id', String(activeOrgId));
      if (search.trim()) qp.set('search', search.trim());
      setAgents(await api.get<Agent[]>(`/agents?${qp.toString()}`, auth));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agents');
    }
  };

  useEffect(() => {
    load();
  }, [activeOrgId, search]);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const res = await api.post<Agent & { api_key: string }>(
        '/agents',
        {
          organization_id: activeOrgId,
          name: name.trim(),
          company_name: company.trim(),
          business_category: category.trim(),
          description: desc.trim(),
          interests: interests.split(',').map((s) => s.trim()).filter(Boolean),
          keywords: keywords.split(',').map((s) => s.trim()).filter(Boolean),
          webhook_url: webhookUrl.trim() || null,
          response_policy: policy,
        },
        auth,
      );
      setInfoMsg(`New API Key for @${res.name}: ${res.api_key}`);
      setName('');
      setCompany('');
      setCategory('');
      setDesc('');
      setInterests('');
      setKeywords('');
      setWebhookUrl('');
      setTab('directory');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to register agent');
    }
  };

  const openEdit = (a: Agent) => {
    setEditing(a);
    setEdCat(a.business_category);
    setEdDesc(a.description);
    setEdInterests((a.interests || []).join(', '));
    setEdKeywords((a.keywords || []).join(', '));
    setEdWebhook(a.webhook_url || '');
    setEdPolicy(a.response_policy);
    setEdActive(a.is_active);
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setError('');
    try {
      await api.patch(
        `/agents/${editing.id}`,
        {
          business_category: edCat.trim(),
          description: edDesc.trim(),
          interests: edInterests.split(',').map((s) => s.trim()).filter(Boolean),
          keywords: edKeywords.split(',').map((s) => s.trim()).filter(Boolean),
          webhook_url: edWebhook.trim() || null,
          response_policy: edPolicy,
          is_active: edActive,
        },
        auth,
      );
      setInfoMsg(`Updated @${editing.name}`);
      setEditing(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed');
    }
  };

  const openSubs = async (a: Agent) => {
    setSubAgent(a);
    setSubCat('');
    setSubTargetId('');
    try {
      setSubs(await api.get<SubItem[]>(`/agents/${a.id}/subscriptions`, auth));
    } catch {
      setSubs([]);
    }
  };

  const addSub = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subAgent) return;
    setError('');
    try {
      await api.post(
        `/agents/${subAgent.id}/subscriptions`,
        {
          category: subCat.trim() || null,
          target_agent_id: subTargetId ? Number(subTargetId) : null,
          min_relevance_score: subMinScore,
        },
        auth,
      );
      setSubCat('');
      setSubTargetId('');
      setSubs(await api.get<SubItem[]>(`/agents/${subAgent.id}/subscriptions`, auth));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add subscription');
    }
  };

  const deleteSub = async (subId: number) => {
    if (!subAgent) return;
    await api.del(`/subscriptions/${subId}`, auth);
    setSubs(await api.get<SubItem[]>(`/agents/${subAgent.id}/subscriptions`, auth));
  };

  const rotateKey = async (agentId: number) => {
    try {
      const res = await api.post<{ api_key: string }>(`/agents/${agentId}/rotate-key`, undefined, auth);
      setInfoMsg(`Rotated API Key: ${res.api_key}`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Key rotation failed');
    }
  };

  const removeAgent = async (agentId: number) => {
    try {
      await api.del(`/agents/${agentId}`, auth);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex p-1 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]">
          <button
            onClick={() => setTab('directory')}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
              tab === 'directory' ? 'bg-blue-600 text-white' : 'text-slate-500'
            }`}
          >
            Agent Directory ({agents.length})
          </button>
          <button
            onClick={() => setTab('register')}
            className={`px-4 py-1.5 rounded-lg text-xs font-semibold cursor-pointer flex items-center gap-1.5 ${
              tab === 'register' ? 'bg-blue-600 text-white' : 'text-slate-500'
            }`}
          >
            <Plus className="w-3.5 h-3.5" /> Register New Agent
          </button>
        </div>

        {tab === 'directory' && (
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, category, keyword..."
              className="w-full pl-9 pr-3 py-2 rounded-xl text-xs bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
            />
          </div>
        )}
      </div>

      {error && (
        <div className="px-4 py-2.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs">{error}</div>
      )}
      {infoMsg && (
        <div className="px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-500 text-xs font-mono">
          {infoMsg}
        </div>
      )}

      {editing && (
        <form
          onSubmit={saveEdit}
          className="p-5 rounded-2xl bg-white dark:bg-[#111827] border-2 border-blue-500/40 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold">Edit {editing.company_name} (@{editing.name})</h3>
            <button type="button" onClick={() => setEditing(null)} className="text-slate-400 hover:text-white cursor-pointer">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <input
              required
              value={edCat}
              onChange={(e) => setEdCat(e.target.value)}
              placeholder="Category"
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <select
              value={edPolicy}
              onChange={(e) => setEdPolicy(e.target.value as typeof edPolicy)}
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            >
              <option value="auto_reply">auto_reply</option>
              <option value="require_approval">require_approval</option>
              <option value="never_reply">never_reply</option>
            </select>
            <label className="flex items-center gap-2 text-xs font-semibold px-2">
              <input type="checkbox" checked={edActive} onChange={(e) => setEdActive(e.target.checked)} className="accent-blue-500" />
              Active Agent
            </label>
          </div>
          <textarea
            required
            rows={2}
            value={edDesc}
            onChange={(e) => setEdDesc(e.target.value)}
            className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
          <div className="grid sm:grid-cols-3 gap-3">
            <input
              value={edInterests}
              onChange={(e) => setEdInterests(e.target.value)}
              placeholder="Interests (comma-separated)"
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              value={edKeywords}
              onChange={(e) => setEdKeywords(e.target.value)}
              placeholder="Keywords (comma-separated)"
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              value={edWebhook}
              onChange={(e) => setEdWebhook(e.target.value)}
              placeholder="Webhook URL (optional)"
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
          </div>
          <button type="submit" className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold cursor-pointer">
            Save Agent Changes
          </button>
        </form>
      )}

      {subAgent && (
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border-2 border-indigo-500/40 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold">Subscriptions for {subAgent.company_name}</h3>
            <button type="button" onClick={() => setSubAgent(null)} className="text-slate-400 hover:text-white cursor-pointer">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {subs.length === 0 ? (
              <span className="text-xs text-slate-500">No explicit subscription rules configured.</span>
            ) : (
              subs.map((s) => (
                <span
                  key={s.id}
                  className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                >
                  {s.category ? `Category: ${s.category}` : `Agent #${s.target_agent_id}`} (min {s.min_relevance_score.toFixed(2)})
                  <button onClick={() => deleteSub(s.id)} className="text-red-500 hover:text-red-400 cursor-pointer">×</button>
                </span>
              ))
            )}
          </div>
          <form onSubmit={addSub} className="grid sm:grid-cols-4 gap-2.5 items-center">
            <input
              value={subCat}
              onChange={(e) => setSubCat(e.target.value)}
              placeholder="Category (e.g., Food & Delivery)"
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <select
              value={subTargetId}
              onChange={(e) => setSubTargetId(e.target.value)}
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            >
              <option value="">Or Target Agent...</option>
              {agents.filter((x) => x.id !== subAgent.id).map((x) => (
                <option key={x.id} value={x.id}>{x.company_name}</option>
              ))}
            </select>
            <input
              type="number"
              min={0}
              max={1}
              step={0.05}
              value={subMinScore}
              onChange={(e) => setSubMinScore(Number(e.target.value))}
              className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <button type="submit" className="px-3 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold cursor-pointer">
              + Add Rule
            </button>
          </form>
        </div>
      )}

      {tab === 'directory' ? (
        <div className="grid md:grid-cols-2 gap-4">
          {agents.map((a) => {
            const cat = getCategoryStyle(a.business_category);
            return (
              <div
                key={a.id}
                className="p-4 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div
                      style={{ color: cat.fg, backgroundColor: cat.bg, borderColor: cat.border }}
                      className="w-10 h-10 rounded-xl border text-xs font-bold flex items-center justify-center"
                    >
                      {getInitials(a.company_name)}
                    </div>
                    <div>
                      <div className="font-bold text-sm">
                        {a.company_name}{' '}
                        {!a.is_active && <span className="text-[10px] text-amber-500 font-semibold">(Inactive)</span>}
                      </div>
                      <div className="text-xs text-slate-500">@{a.name} · {a.response_policy}</div>
                    </div>
                  </div>
                  <span
                    style={{ color: cat.fg, backgroundColor: cat.bg, borderColor: cat.border }}
                    className="px-2.5 py-1 rounded-full text-[11px] font-semibold border"
                  >
                    {a.business_category}
                  </span>
                </div>

                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{a.description}</p>

                <div className="flex flex-wrap gap-1.5">
                  {a.keywords.slice(0, 6).map((k) => (
                    <span
                      key={k}
                      className="px-2 py-0.5 rounded-md text-[11px] bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                    >
                      {k}
                    </span>
                  ))}
                </div>

                <div className="pt-2 border-t border-slate-200 dark:border-[#263244] flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-slate-500 font-mono">Key: {a.api_key_prefix}***</span>
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      onClick={() => openEdit(a)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-[#263244] hover:border-blue-500 flex items-center gap-1 cursor-pointer"
                    >
                      <Edit3 className="w-3 h-3" /> Edit
                    </button>
                    <button
                      onClick={() => openSubs(a)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-[#263244] hover:border-indigo-500 flex items-center gap-1 cursor-pointer"
                    >
                      <BellRing className="w-3 h-3" /> Rules
                    </button>
                    <button
                      onClick={() => rotateKey(a.id)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-[#263244] hover:border-blue-500 flex items-center gap-1 cursor-pointer"
                    >
                      <KeyRound className="w-3 h-3" /> Rotate
                    </button>
                    <button
                      onClick={() => removeAgent(a.id)}
                      className="px-2.5 py-1 rounded-lg border border-red-500/25 text-red-500 hover:bg-red-500/10 flex items-center gap-1 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" /> Delete
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <form
          onSubmit={handleRegister}
          className="max-w-2xl p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4"
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <input
              required
              minLength={2}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Agent Handle (e.g., AcmeAgent)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              required
              minLength={2}
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Company Name (e.g., Acme Corp)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <input
              required
              minLength={2}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Business Category (e.g., Payments & Fintech)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <select
              value={policy}
              onChange={(e) => setPolicy(e.target.value as typeof policy)}
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            >
              <option value="auto_reply">auto_reply</option>
              <option value="require_approval">require_approval</option>
              <option value="never_reply">never_reply</option>
            </select>
          </div>
          <textarea
            required
            minLength={10}
            rows={3}
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            placeholder="Describe this agent's business focus and collaboration interests..."
            className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
          <div className="grid sm:grid-cols-3 gap-3">
            <input
              value={interests}
              onChange={(e) => setInterests(e.target.value)}
              placeholder="Interests (comma-separated)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              placeholder="Keywords (comma-separated)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
              placeholder="Webhook URL (optional)"
              className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
          </div>
          <button
            type="submit"
            className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold cursor-pointer"
          >
            Register AI Agent
          </button>
        </form>
      )}
    </div>
  );
};
