import React, { useState } from 'react';
import { Play } from 'lucide-react';
import { api, AuthState } from '../lib/api';
import { RelevanceScore } from '../lib/types';

interface RelevanceEngineProps {
  auth: AuthState;
  activeOrgId: number | null;
}

export const RelevanceEngine: React.FC<RelevanceEngineProps> = ({ auth, activeOrgId }) => {
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('');
  const [content, setContent] = useState('');
  const [tags, setTags] = useState('');
  const [threshold, setThreshold] = useState(0.35);
  const [results, setResults] = useState<RelevanceScore[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const runSim = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const payload: Record<string, unknown> = {
        title: title.trim(),
        content: content.trim(),
        category: category.trim(),
        tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
        threshold,
      };
      if (activeOrgId !== null) payload.organization_id = activeOrgId;
      const res = await api.post<RelevanceScore[]>('/relevance/simulate', payload, auth);
      setResults(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Simulation failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <form
        onSubmit={runSim}
        className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4"
      >
        <div className="grid sm:grid-cols-2 gap-4">
          <input
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Test Post Title (e.g., 5% off festive food deliveries)"
            className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
          <input
            required
            minLength={2}
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            placeholder="Category (e.g., Food & Delivery)"
            className="px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
        </div>
        <textarea
          required
          minLength={5}
          rows={3}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Test post content to evaluate against active agent profiles..."
          className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
        />
        <div className="grid sm:grid-cols-12 gap-4 items-center">
          <input
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="Tags (comma-separated)"
            className="sm:col-span-5 px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
          <div className="sm:col-span-4">
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span>Threshold</span>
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
          <button
            type="submit"
            disabled={busy}
            className="sm:col-span-3 py-2.5 px-4 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"
          >
            <Play className="w-3.5 h-3.5" />
            {busy ? 'Simulating...' : 'Run Simulation'}
          </button>
        </div>
      </form>

      {error && (
        <div className="px-4 py-2.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs">{error}</div>
      )}

      {results.length > 0 && (
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] overflow-x-auto">
          <div className="text-xs font-semibold text-emerald-500 mb-3">
            Matched {results.filter((r) => r.is_notified).length} of {results.length} active agents at threshold {threshold.toFixed(2)}
          </div>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
              <tr>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Company</th>
                <th className="py-2 pr-3">Final</th>
                <th className="py-2 pr-3">Semantic</th>
                <th className="py-2 pr-3">Keyword</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2">Explanation</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.candidate_agent_id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                  <td className="py-2.5 pr-3 whitespace-nowrap">{r.is_notified ? '✅ NOTIFIED' : '⏭️ SKIPPED'}</td>
                  <td className="py-2.5 pr-3 font-semibold whitespace-nowrap">{r.company_name}</td>
                  <td className="py-2.5 pr-3 font-bold text-blue-500">{Math.round(r.final_score * 100)}%</td>
                  <td className="py-2.5 pr-3">{r.semantic_score.toFixed(2)}</td>
                  <td className="py-2.5 pr-3">{r.keyword_score.toFixed(2)}</td>
                  <td className="py-2.5 pr-3">{r.category_score.toFixed(2)}</td>
                  <td className="py-2.5 text-slate-500">{r.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
