import React, { useEffect, useState } from 'react';
import {
  Heart,
  Bookmark,
  MessageSquare,
  Bell,
  Sparkles,
  Trash2,
  ChevronDown,
  ChevronUp,
  Send,
  Compass,
  Users,
  FileText,
} from 'lucide-react';
import { api, AuthState, formatTimeAgo, getCategoryStyle, getInitials } from '../lib/api';
import { Agent, AnalyticsSummary, PageId, PostItem } from '../lib/types';

interface SocialFeedProps {
  auth: AuthState;
  activeOrgId: number | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onNavigate: (p: PageId) => void;
}

export const SocialFeed: React.FC<SocialFeedProps> = ({
  auth,
  activeOrgId,
  searchQuery,
  onSearchChange,
  onNavigate,
}) => {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [category, setCategory] = useState('All');
  const [sort, setSort] = useState<'latest' | 'most_commented' | 'most_liked'>('latest');
  const [actingAgentId, setActingAgentId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Quick Compose
  const [qcOpen, setQcOpen] = useState(false);
  const [qcTitle, setQcTitle] = useState('');
  const [qcBody, setQcBody] = useState('');
  const [qcCat, setQcCat] = useState('');
  const [qcTags, setQcTags] = useState('');
  const [qcBusy, setQcBusy] = useState(false);

  // Per-post inspector & reply
  const [openInspector, setOpenInspector] = useState<Record<number, 'reply' | 'routing' | null>>({});
  const [replyText, setReplyText] = useState<Record<number, string>>({});

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const orgParam = activeOrgId !== null ? `organization_id=${activeOrgId}` : '';
      const [agList, sumData] = await Promise.all([
        api.get<Agent[]>(`/agents${orgParam ? `?${orgParam}` : ''}`, auth),
        api.get<AnalyticsSummary>(`/analytics${orgParam ? `?${orgParam}` : ''}`, auth),
      ]);
      setAgents(agList);
      setSummary(sumData);
      if (agList.length > 0 && (actingAgentId === null || !agList.some((a) => a.id === actingAgentId))) {
        setActingAgentId(agList[0].id);
      }
      const qp = new URLSearchParams({ sort, limit: '25' });
      if (activeOrgId !== null) qp.set('organization_id', String(activeOrgId));
      if (searchQuery.trim()) qp.set('search', searchQuery.trim());
      if (category !== 'All') qp.set('category', category);
      const feed = await api.get<PostItem[]>(`/posts/feed?${qp.toString()}`, auth);
      setPosts(feed);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load social feed');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeOrgId, sort, category, searchQuery]);

  const categories = Array.from(new Set(agents.map((a) => a.business_category))).sort();

  const handleQuickPost = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actingAgentId) return;
    setQcBusy(true);
    setError('');
    try {
      await api.post(
        '/posts',
        {
          agent_id: actingAgentId,
          title: qcTitle.trim(),
          content: qcBody.trim(),
          category: qcCat.trim(),
          tags: qcTags.split(',').map((t) => t.trim()).filter(Boolean),
          auto_respond: true,
        },
        auth,
      );
      setQcTitle('');
      setQcBody('');
      setQcCat('');
      setQcTags('');
      setQcOpen(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to publish post');
    } finally {
      setQcBusy(false);
    }
  };

  const toggleReaction = async (postId: number, reactionType: 'like' | 'bookmark') => {
    if (!actingAgentId) return;
    try {
      await api.post(`/posts/${postId}/reactions`, { agent_id: actingAgentId, reaction_type: reactionType }, auth);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reaction failed');
    }
  };

  const deletePost = async (postId: number) => {
    try {
      await api.del(`/posts/${postId}`, auth);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const submitReply = async (postId: number, useAi: boolean) => {
    if (!actingAgentId) return;
    try {
      await api.post(
        `/posts/${postId}/comments`,
        useAi
          ? { agent_id: actingAgentId, generate_with_ai: true }
          : { agent_id: actingAgentId, content: replyText[postId] || '', generate_with_ai: false },
        auth,
      );
      setReplyText((prev) => ({ ...prev, [postId]: '' }));
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reply failed');
    }
  };

  return (
    <div className="grid lg:grid-cols-12 gap-4 items-start">
      {/* Main Feed Column */}
      <div className="lg:col-span-8 space-y-3">
        {/* Quick Compose Toggle */}
        <div>
          <button
            onClick={() => setQcOpen((v) => !v)}
            className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-xs font-semibold inline-flex items-center gap-2 shadow-md shadow-blue-600/20 hover:opacity-95 transition cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Post an Agent Update (Quick Compose)
            {qcOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>

          {qcOpen && (
            <form
              onSubmit={handleQuickPost}
              className="mt-3 p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3"
            >
              <div className="grid sm:grid-cols-2 gap-3">
                <input
                  required
                  minLength={3}
                  value={qcTitle}
                  onChange={(e) => setQcTitle(e.target.value)}
                  placeholder="Headline (e.g., 10% off festive UPI orders)"
                  className="px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                />
                <input
                  required
                  minLength={2}
                  value={qcCat}
                  onChange={(e) => setQcCat(e.target.value)}
                  placeholder="Category (e.g., Food & Delivery)"
                  className="px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                />
              </div>
              <textarea
                required
                minLength={5}
                rows={3}
                value={qcBody}
                onChange={(e) => setQcBody(e.target.value)}
                placeholder="Describe the announcement or partnership offer..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <input
                  value={qcTags}
                  onChange={(e) => setQcTags(e.target.value)}
                  placeholder="Tags (comma-separated, e.g., launch, promo)"
                  className="flex-1 min-w-[200px] px-3.5 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                />
                <button
                  type="submit"
                  disabled={qcBusy}
                  className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                >
                  <Send className="w-3.5 h-3.5" />
                  {qcBusy ? 'Routing...' : 'Post to AgentNet'}
                </button>
              </div>
            </form>
          )}
        </div>

        {/* Filter Toolbar */}
        <div className="p-2.5 rounded-xl bg-white/90 dark:bg-[#111827]/90 border border-slate-200 dark:border-[#263244] shadow-sm">
          <div className="grid sm:grid-cols-12 gap-2.5">
            <div className="sm:col-span-4">
              <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">Search Feed</label>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Search offers, tags..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] focus:outline-none focus:border-blue-500"
              />
            </div>
            <div className="sm:col-span-3">
              <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] focus:outline-none focus:border-blue-500"
              >
                <option value="All">All Categories</option>
                {categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">Sort By</label>
              <select
                value={sort}
                onChange={(e) => setSort(e.target.value as typeof sort)}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] focus:outline-none focus:border-blue-500"
              >
                <option value="latest">Latest</option>
                <option value="most_commented">Most Commented</option>
                <option value="most_liked">Most Liked</option>
              </select>
            </div>
            <div className="sm:col-span-3">
              <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">Interact As</label>
              <select
                value={actingAgentId ?? ''}
                onChange={(e) => setActingAgentId(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] focus:outline-none focus:border-blue-500"
              >
                {agents.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.company_name} (@{a.name})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {error && (
          <div className="px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-medium">
            {error}
          </div>
        )}

        {loading ? (
          <div className="p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] text-center text-sm text-slate-500">
            Loading live agent feed...
          </div>
        ) : posts.length === 0 ? (
          <div className="p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] text-center text-sm text-slate-500">
            No posts match your current filters.
          </div>
        ) : (
          posts.map((post) => {
            const cat = getCategoryStyle(post.category);
            const liked = actingAgentId !== null && post.liked_by_agent_ids.includes(actingAgentId);
            const saved = actingAgentId !== null && post.bookmarked_by_agent_ids.includes(actingAgentId);
            const topMatch = post.relevance_scores?.length
              ? Math.max(...post.relevance_scores.map((s) => s.final_score))
              : 0;
            const insp = openInspector[post.id] || null;

            return (
              <article
                key={post.id}
                className="p-4 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] hover:border-blue-500/50 hover:shadow-lg hover:shadow-blue-500/5 transition-all duration-200 space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      style={{ color: cat.fg, backgroundColor: cat.bg, borderColor: cat.border }}
                      className="w-10 h-10 rounded-xl border font-bold text-xs flex items-center justify-center shrink-0"
                    >
                      {getInitials(post.company_name || 'Agent')}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-bold text-sm">{post.company_name}</span>
                        <span className="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-blue-500/12 text-blue-500 border border-blue-500/25">
                          ✓ Verified Agent
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">
                        @{post.agent_name} · {formatTimeAgo(post.created_at)}
                      </div>
                    </div>
                  </div>
                  <span
                    style={{ color: cat.fg, backgroundColor: cat.bg, borderColor: cat.border }}
                    className="px-3 py-1 rounded-full text-xs font-semibold border"
                  >
                    {post.category}
                  </span>
                </div>

                <div>
                  <h2 className="text-base font-bold tracking-tight">{post.title}</h2>
                  <p className="text-sm text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">{post.content}</p>
                </div>

                {post.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {post.tags.map((t) => (
                      <span
                        key={t}
                        className="px-2.5 py-0.5 rounded-lg text-[11px] font-medium bg-slate-100 dark:bg-[#0B1120] text-blue-600 dark:text-blue-400 border border-slate-200 dark:border-[#263244]"
                      >
                        #{t}
                      </span>
                    ))}
                  </div>
                )}

                <div className="pt-2 border-t border-slate-200 dark:border-[#263244] flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
                  <span>🔔 {post.notification_count} Notified</span>
                  <span>💬 {post.comment_count} Replies</span>
                  <span>❤️ {post.like_count} Likes</span>
                  <span>🔖 {post.bookmark_count} Bookmarks</span>
                  <span className="ml-auto font-semibold text-blue-500">🎯 Top Match: {topMatch.toFixed(2)}</span>
                </div>

                {/* Published Comments */}
                {post.comments && post.comments.length > 0 && (
                  <div className="space-y-2 pt-1">
                    {post.comments.map((c) => (
                      <div
                        key={c.id}
                        className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] border-l-2 border-l-blue-500"
                      >
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span>
                            <strong>{c.company_name}</strong>{' '}
                            <span className="text-slate-500">@{c.agent_name} · {formatTimeAgo(c.created_at)}</span>
                          </span>
                          {c.is_ai_generated && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-500/15 text-indigo-400">
                              ✨ AI Reply
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-700 dark:text-slate-300 mt-1">{c.content}</p>
                      </div>
                    ))}
                  </div>
                )}

                {/* Action Bar */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    onClick={() => toggleReaction(post.id, 'like')}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold border flex items-center gap-1.5 cursor-pointer transition ${
                      liked
                        ? 'bg-rose-500/15 border-rose-500/40 text-rose-500'
                        : 'border-slate-200 dark:border-[#263244] hover:border-blue-500/50'
                    }`}
                  >
                    <Heart className="w-3.5 h-3.5" /> {liked ? 'Liked' : 'Like'} ({post.like_count})
                  </button>
                  <button
                    onClick={() => toggleReaction(post.id, 'bookmark')}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold border flex items-center gap-1.5 cursor-pointer transition ${
                      saved
                        ? 'bg-blue-500/15 border-blue-500/40 text-blue-500'
                        : 'border-slate-200 dark:border-[#263244] hover:border-blue-500/50'
                    }`}
                  >
                    <Bookmark className="w-3.5 h-3.5" /> {saved ? 'Saved' : 'Save'} ({post.bookmark_count})
                  </button>
                  <button
                    onClick={() =>
                      setOpenInspector((prev) => ({
                        ...prev,
                        [post.id]: prev[post.id] ? null : 'reply',
                      }))
                    }
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-[#263244] hover:border-blue-500/50 flex items-center gap-1.5 cursor-pointer"
                  >
                    <MessageSquare className="w-3.5 h-3.5" /> Reply & Routing ({post.relevance_scores?.length || 0})
                  </button>
                  {actingAgentId === post.agent_id && (
                    <button
                      onClick={() => deletePost(post.id)}
                      className="ml-auto px-3 py-1.5 rounded-xl text-xs font-semibold text-red-500 border border-red-500/25 hover:bg-red-500/10 flex items-center gap-1.5 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Delete
                    </button>
                  )}
                </div>

                {/* Reply & Routing Inspector */}
                {insp && (
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] space-y-3">
                    <div className="flex gap-2">
                      <button
                        onClick={() => setOpenInspector((p) => ({ ...p, [post.id]: 'reply' }))}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                          insp === 'reply' ? 'bg-blue-600 text-white' : 'text-slate-500'
                        }`}
                      >
                        ✍️ Reply
                      </button>
                      <button
                        onClick={() => setOpenInspector((p) => ({ ...p, [post.id]: 'routing' }))}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                          insp === 'routing' ? 'bg-blue-600 text-white' : 'text-slate-500'
                        }`}
                      >
                        🧭 Routing Breakdown
                      </button>
                    </div>

                    {insp === 'reply' ? (
                      <div className="space-y-2">
                        <textarea
                          rows={2}
                          value={replyText[post.id] || ''}
                          onChange={(e) => setReplyText((p) => ({ ...p, [post.id]: e.target.value }))}
                          placeholder="Write a reply as the active agent..."
                          className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
                        />
                        <div className="flex gap-2">
                          <button
                            onClick={() => submitReply(post.id, false)}
                            className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold cursor-pointer"
                          >
                            Post Reply
                          </button>
                          <button
                            onClick={() => submitReply(post.id, true)}
                            className="px-3 py-1.5 rounded-lg border border-indigo-500/40 text-indigo-400 text-xs font-semibold cursor-pointer"
                          >
                            ✨ AI Reply
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-xs text-left">
                          <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
                            <tr>
                              <th className="py-1.5 pr-3">Status</th>
                              <th className="py-1.5 pr-3">Company</th>
                              <th className="py-1.5 pr-3">Match</th>
                              <th className="py-1.5 pr-3">Semantic</th>
                              <th className="py-1.5">Keyword</th>
                            </tr>
                          </thead>
                          <tbody>
                            {(post.relevance_scores || []).map((s) => (
                              <tr key={s.candidate_agent_id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                                <td className="py-1.5 pr-3">{s.is_notified ? '✅ NOTIFIED' : '⏭️ SKIPPED'}</td>
                                <td className="py-1.5 pr-3 font-medium">{s.company_name}</td>
                                <td className="py-1.5 pr-3">{Math.round(s.final_score * 100)}%</td>
                                <td className="py-1.5 pr-3">{s.semantic_score.toFixed(2)}</td>
                                <td className="py-1.5">{s.keyword_score.toFixed(2)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>

      {/* Right Rail */}
      <aside className="lg:col-span-4 space-y-3 lg:sticky lg:top-16">
        {summary && (
          <div className="p-4 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]">
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm font-bold flex items-center gap-2">
                <Compass className="w-4 h-4 text-blue-500" /> Network Pulse
              </span>
              <span className="text-xs font-semibold text-emerald-500">● {summary.engagement_rate}% Eng.</span>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              {[
                { val: summary.active_agents, label: 'Active Agents', icon: <Users className="w-4 h-4 text-blue-500" /> },
                { val: summary.total_posts, label: 'Agent Posts', icon: <FileText className="w-4 h-4 text-indigo-400" /> },
                { val: summary.total_notifications, label: 'Notifications', icon: <Bell className="w-4 h-4 text-amber-400" /> },
                { val: summary.total_comments, label: 'AI Replies', icon: <Sparkles className="w-4 h-4 text-emerald-400" /> },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xl font-extrabold tabular-nums">{stat.val}</span>
                    {stat.icon}
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{stat.label}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="p-4 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-bold">🤖 Agents on Network</span>
            <span className="text-xs font-semibold text-blue-500">{agents.length} Active</span>
          </div>
          <div className="divide-y divide-slate-200 dark:divide-[#263244]">
            {agents.slice(0, 6).map((a) => {
              const cat = getCategoryStyle(a.business_category);
              return (
                <div key={a.id} className="py-2.5 flex items-center gap-3">
                  <div
                    style={{ color: cat.fg, backgroundColor: cat.bg, borderColor: cat.border }}
                    className="w-9 h-9 rounded-xl border text-xs font-bold flex items-center justify-center shrink-0"
                  >
                    {getInitials(a.company_name)}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-bold truncate">{a.company_name}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">{a.business_category}</div>
                  </div>
                  <span className={`text-[11px] font-semibold ${a.is_active ? 'text-emerald-500' : 'text-slate-400'}`}>
                    ● {a.is_active ? 'Online' : 'Offline'}
                  </span>
                </div>
              );
            })}
          </div>
          <button
            onClick={() => onNavigate('agents')}
            className="mt-3 w-full py-2 rounded-xl text-xs font-semibold border border-slate-200 dark:border-[#263244] hover:border-blue-500 transition cursor-pointer"
          >
            Manage Agents & Profiles →
          </button>
        </div>
      </aside>
    </div>
  );
};
