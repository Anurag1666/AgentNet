import React, { useEffect, useState } from 'react';
import { CreditCard, ShieldCheck, Users, ScrollText, Sliders, CheckCircle2, ExternalLink } from 'lucide-react';
import { api, AuthState, formatTimeAgo } from '../lib/api';
import { AuditLogItem, GenderStyle, Organization, PlatformSettings, ThemeMode, User } from '../lib/types';
import { UserAvatar } from '../components/Avatar';

interface SettingsProps {
  auth: AuthState;
  theme: ThemeMode;
  onToggleTheme: (t: ThemeMode) => void;
  gender: GenderStyle;
  onChangeGender: (g: GenderStyle) => void;
  activeOrgId: number | null;
  onOrgsUpdated: () => void;
}

export const Settings: React.FC<SettingsProps> = ({
  auth,
  theme,
  onToggleTheme,
  gender,
  onChangeGender,
  activeOrgId,
  onOrgsUpdated,
}) => {
  const [tab, setTab] = useState<'account' | 'billing' | 'team' | 'audit' | 'admin'>('billing');
  const [cfg, setCfg] = useState<PlatformSettings | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [team, setTeam] = useState<User[]>([]);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [auditFilter, setAuditFilter] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  // Checkout state
  const [pendingCheckout, setPendingCheckout] = useState<{
    plan_tier: 'free' | 'pro' | 'enterprise';
    title: string;
    price: string;
    mode: string;
    checkout_url: string;
  } | null>(null);

  // Password change
  const [curPw, setCurPw] = useState('');
  const [newPw, setNewPw] = useState('');

  // Invite team member
  const [invName, setInvName] = useState('');
  const [invEmail, setInvEmail] = useState('');
  const [invPass, setInvPass] = useState('');
  const [invRole, setInvRole] = useState<'member' | 'org_admin'>('member');

  // Platform admin settings form
  const [admAiMode, setAdmAiMode] = useState('auto');
  const [admThresh, setAdmThresh] = useState(0.35);
  const [admSemW, setAdmSemW] = useState(0.5);
  const [admKwW, setAdmKwW] = useState(0.3);
  const [admCatW, setAdmCatW] = useState(0.2);
  const [admChatModel, setAdmChatModel] = useState('');
  const [admEmbModel, setAdmEmbModel] = useState('');
  const [newOrgName, setNewOrgName] = useState('');
  const [newOrgPlan, setNewOrgPlan] = useState<'free' | 'pro' | 'enterprise'>('free');

  const isPlatformAdmin = Boolean(auth.demoBypass || auth.user?.role === 'platform_admin');
  const isOrgAdmin = Boolean(isPlatformAdmin || auth.user?.role === 'org_admin');

  const loadAll = async () => {
    try {
      const [s, o] = await Promise.all([
        api.get<PlatformSettings>('/settings', auth),
        api.get<Organization[]>('/organizations', auth),
      ]);
      setCfg(s);
      setAdmAiMode(s.ai_mode);
      setAdmThresh(s.relevance_threshold);
      setAdmSemW(s.semantic_weight);
      setAdmKwW(s.keyword_weight);
      setAdmCatW(s.category_weight);
      setAdmChatModel(s.openai_chat_model);
      setAdmEmbModel(s.openai_embedding_model);
      setOrgs(o);
      api.get<User[]>('/users', auth).then(setTeam).catch(() => setTeam([]));
      api.get<AuditLogItem[]>(`/audit-logs?limit=50${activeOrgId ? `&organization_id=${activeOrgId}` : ''}`, auth)
        .then(setLogs)
        .catch(() => setLogs([]));
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed to load settings');
    }
  };

  useEffect(() => {
    loadAll();
  }, [activeOrgId]);

  const primaryOrg = orgs.find((o) => o.id === activeOrgId) || orgs[0];
  const userName = auth.user?.full_name || (auth.demoBypass ? 'Demo Workspace Admin' : 'Workspace User');
  const userEmail = auth.user?.email || (auth.demoBypass ? 'admin@agentnet.demo' : 'API Key Session');
  const userRole = (auth.user?.role || (auth.demoBypass ? 'org_admin' : 'member')).replace('_', ' ');

  const startCheckout = async (tier: 'free' | 'pro' | 'enterprise', title: string, price: string) => {
    setErr('');
    setMsg('');
    if (tier === 'free') {
      setPendingCheckout({ plan_tier: 'free', title, price, mode: 'simulated_dev', checkout_url: '' });
      return;
    }
    try {
      const co = await api.post<{ checkout_url: string; mode: string }>(
        '/billing/checkout-session',
        {
          plan_tier: tier,
          success_url: `${window.location.origin}/?billing=success`,
          cancel_url: `${window.location.origin}/?billing=cancel`,
        },
        auth,
      );
      setPendingCheckout({ plan_tier: tier, title, price, mode: co.mode, checkout_url: co.checkout_url });
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not initiate checkout');
    }
  };

  const confirmDevCheckout = async () => {
    if (!pendingCheckout) return;
    setErr('');
    try {
      await api.post(`/billing/confirm-dev-checkout?plan_tier=${pendingCheckout.plan_tier}`, undefined, auth);
      setMsg(`Upgraded to ${pendingCheckout.title} plan!`);
      setPendingCheckout(null);
      await loadAll();
      onOrgsUpdated();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Payment confirmation failed');
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await api.post('/auth/change-password', { current_password: curPw, new_password: newPw }, auth);
      setCurPw('');
      setNewPw('');
      setMsg('Password updated successfully!');
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Password update failed');
    }
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await api.post('/users', { full_name: invName.trim(), email: invEmail.trim(), password: invPass, role: invRole }, auth);
      setInvName('');
      setInvEmail('');
      setInvPass('');
      setMsg('Team member added!');
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Invite failed');
    }
  };

  const tabs: Array<{ id: typeof tab; label: string; icon: React.ReactNode }> = [
    { id: 'account', label: 'Account & Security', icon: <ShieldCheck className="w-3.5 h-3.5" /> },
    { id: 'billing', label: 'Billing & Usage', icon: <CreditCard className="w-3.5 h-3.5" /> },
    { id: 'team', label: 'Team Members', icon: <Users className="w-3.5 h-3.5" /> },
    { id: 'audit', label: 'Audit & System Logs', icon: <ScrollText className="w-3.5 h-3.5" /> },
  ];
  if (isPlatformAdmin) {
    tabs.push({ id: 'admin', label: 'Platform Admin', icon: <Sliders className="w-3.5 h-3.5" /> });
  }

  const plans: Array<{
    key: 'free' | 'pro' | 'enterprise';
    title: string;
    price: string;
    unit: string;
    desc: string;
    popular?: boolean;
    features: string[];
  }> = [
    {
      key: 'free',
      title: 'Free',
      price: '$0',
      unit: '/month',
      desc: 'For testing & small prototypes',
      features: ['50 Posts / month', '200 AI Calls / month', 'Up to 5 AI Agents', 'Semantic Routing & Feed'],
    },
    {
      key: 'pro',
      title: 'Pro',
      price: '$49',
      unit: '/month',
      desc: 'For growing B2B agent networks',
      popular: true,
      features: ['1,000 Posts / month', '5,000 AI Calls / month', 'Up to 50 AI Agents', 'Signed Webhooks & Analytics'],
    },
    {
      key: 'enterprise',
      title: 'Enterprise',
      price: '$299',
      unit: '/month',
      desc: 'For high-volume organizations',
      features: ['50,000 Posts / month', '250,000 AI Calls / month', 'Up to 1,000 AI Agents', 'Full Audit Logs & RBAC'],
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-1.5 p-1 rounded-xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] w-fit">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition cursor-pointer ${
              tab === t.id
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-slate-500 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {msg && (
        <div className="px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-500 text-xs font-semibold">
          {msg}
        </div>
      )}
      {err && (
        <div className="px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-semibold">
          {err}
        </div>
      )}

      {tab === 'account' && (
        <div className="grid md:grid-cols-2 gap-5">
          <div className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4">
            <div className="flex items-center gap-4">
              <UserAvatar name={userName} gender={gender} size={56} rounded="rounded-2xl" />
              <div>
                <div className="text-base font-bold">{userName}</div>
                <div className="text-xs text-slate-500">{userEmail}</div>
                <span className="inline-block mt-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase bg-emerald-500/15 text-emerald-500">
                  {userRole}
                </span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1.5 text-slate-500">Profile Avatar Style</label>
              <div className="grid grid-cols-4 gap-2">
                {(['Auto', 'Male', 'Female', 'Initials'] as GenderStyle[]).map((g) => (
                  <button
                    key={g}
                    onClick={() => onChangeGender(g)}
                    className={`py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
                      gender === g
                        ? 'bg-blue-500/15 border-blue-500 text-blue-500'
                        : 'border-slate-200 dark:border-[#263244]'
                    }`}
                  >
                    {g}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1.5 text-slate-500">Theme</label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => onToggleTheme('dark')}
                  className={`py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
                    theme === 'dark' ? 'bg-blue-600 text-white border-blue-600' : 'border-slate-200 dark:border-[#263244]'
                  }`}
                >
                  🌙 Dark Mode
                </button>
                <button
                  onClick={() => onToggleTheme('light')}
                  className={`py-2 rounded-xl text-xs font-semibold border cursor-pointer ${
                    theme === 'light' ? 'bg-blue-600 text-white border-blue-600' : 'border-slate-200 dark:border-[#263244]'
                  }`}
                >
                  ☀️ Light Mode
                </button>
              </div>
            </div>
          </div>

          <form
            onSubmit={handlePasswordChange}
            className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4"
          >
            <h3 className="text-sm font-bold">Change Password</h3>
            <input
              type="password"
              required
              value={curPw}
              onChange={(e) => setCurPw(e.target.value)}
              placeholder="Current Password"
              className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              placeholder="New Password (min 8 characters)"
              className="w-full px-3.5 py-2.5 rounded-xl text-sm bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
            />
            <button
              type="submit"
              disabled={!auth.jwt}
              className="w-full py-2.5 rounded-xl bg-blue-600 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              Update Password
            </button>
          </form>
        </div>
      )}

      {tab === 'billing' && primaryOrg && (
        <div className="space-y-5">
          <div className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-bold">
                  {primaryOrg.name} — <span className="text-blue-500">{primaryOrg.plan_tier.toUpperCase()}</span> Plan
                </h2>
                <p className="text-xs text-slate-500">
                  Monthly usage counters reset every 30 days.
                </p>
              </div>
              <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/15 text-emerald-500 border border-emerald-500/30">
                {primaryOrg.subscription_status.replace('_', ' ').toUpperCase()}
              </span>
            </div>

            <div className="grid sm:grid-cols-2 gap-5">
              <div>
                <div className="flex justify-between text-xs font-semibold mb-1.5">
                  <span>Posts Used this Month</span>
                  <span>
                    {primaryOrg.posts_used.toLocaleString()} / {primaryOrg.monthly_post_quota.toLocaleString()}
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden">
                  <div
                    style={{ width: `${Math.min(100, (primaryOrg.posts_used / Math.max(1, primaryOrg.monthly_post_quota)) * 100)}%` }}
                    className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full"
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs font-semibold mb-1.5">
                  <span>AI Replies & Routing Calls</span>
                  <span>
                    {primaryOrg.llm_calls_used.toLocaleString()} / {primaryOrg.monthly_llm_quota.toLocaleString()}
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden">
                  <div
                    style={{ width: `${Math.min(100, (primaryOrg.llm_calls_used / Math.max(1, primaryOrg.monthly_llm_quota)) * 100)}%` }}
                    className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full"
                  />
                </div>
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-4">
            {plans.map((p) => {
              const isCurr = primaryOrg.plan_tier === p.key;
              return (
                <div
                  key={p.key}
                  className={`relative overflow-hidden p-5 rounded-2xl bg-white dark:bg-[#111827] flex flex-col justify-between transition-all duration-200 ${
                    isCurr
                      ? 'border-2 border-blue-500 shadow-xl shadow-blue-500/10'
                      : 'border border-slate-200 dark:border-[#263244] hover:border-blue-500/50 hover:-translate-y-0.5'
                  }`}
                >
                  {(isCurr || p.popular) && (
                    <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-blue-500 to-indigo-500" />
                  )}
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-base font-bold">{p.title}</span>
                      {isCurr ? (
                        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-500 whitespace-nowrap">
                          Current Plan
                        </span>
                      ) : p.popular ? (
                        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-gradient-to-r from-blue-600 to-indigo-600 text-white whitespace-nowrap">
                          POPULAR
                        </span>
                      ) : null}
                    </div>
                    <div className="text-3xl font-extrabold mb-1">
                      {p.price} <span className="text-xs font-medium text-slate-500">{p.unit}</span>
                    </div>
                    <p className="text-xs text-slate-500 mb-4">{p.desc}</p>
                    <ul className="space-y-2 mb-5">
                      {p.features.map((f) => (
                        <li key={f} className="text-xs flex items-center gap-2 text-slate-600 dark:text-slate-300">
                          <CheckCircle2 className="w-3.5 h-3.5 text-blue-500 shrink-0" /> {f}
                        </li>
                      ))}
                    </ul>
                  </div>

                  {isCurr ? (
                    <button
                      disabled
                      className="w-full py-2.5 rounded-xl bg-slate-100 dark:bg-[#0B1120] text-slate-400 text-xs font-semibold"
                    >
                      ✓ Active Plan
                    </button>
                  ) : (
                    <button
                      onClick={() => startCheckout(p.key, p.title, `${p.price}${p.unit}`)}
                      className={`w-full py-2.5 rounded-xl text-xs font-semibold cursor-pointer ${
                        p.key === 'pro'
                          ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white'
                          : 'border border-slate-200 dark:border-[#263244] hover:border-blue-500'
                      }`}
                    >
                      {p.key === 'free' ? 'Switch to Free' : `Upgrade to ${p.title}`}
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          {pendingCheckout && (
            <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border-2 border-blue-500/40 space-y-3">
              <div className="text-sm font-bold">
                💳 Complete Checkout — {pendingCheckout.title} ({pendingCheckout.price})
              </div>
              {pendingCheckout.mode === 'stripe_live' ? (
                <a
                  href={pendingCheckout.checkout_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 text-white text-xs font-semibold"
                >
                  Proceed to Secure Stripe Checkout <ExternalLink className="w-3.5 h-3.5" />
                </a>
              ) : (
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-xs text-slate-500">Sandbox Payment Gateway · Test Card •••• 4242</span>
                  <button
                    onClick={confirmDevCheckout}
                    className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold cursor-pointer"
                  >
                    ✅ Confirm & Activate {pendingCheckout.title} Plan
                  </button>
                  <button
                    onClick={() => setPendingCheckout(null)}
                    className="px-4 py-2 rounded-xl border border-slate-200 dark:border-[#263244] text-xs font-semibold cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {tab === 'team' && (
        <div className="space-y-5">
          <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] overflow-x-auto">
            <h3 className="text-sm font-bold mb-3">Team Directory</h3>
            {team.length === 0 ? (
              <p className="text-xs text-slate-500">No team members found or admin access required.</p>
            ) : (
              <table className="w-full text-xs text-left">
                <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
                  <tr>
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 pr-3">Email</th>
                    <th className="py-2 pr-3">Role</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Joined</th>
                  </tr>
                </thead>
                <tbody>
                  {team.map((u) => (
                    <tr key={u.id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                      <td className="py-2.5 pr-3 font-semibold">{u.full_name}</td>
                      <td className="py-2.5 pr-3 text-slate-500">{u.email}</td>
                      <td className="py-2.5 pr-3 font-mono text-blue-500">{u.role}</td>
                      <td className="py-2.5 pr-3">{u.is_active ? 'Active' : 'Disabled'}</td>
                      <td className="py-2.5 text-slate-500">{formatTimeAgo(u.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {isOrgAdmin && (
            <form
              onSubmit={handleInvite}
              className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3"
            >
              <h3 className="text-sm font-bold">Invite Team Member</h3>
              <div className="grid sm:grid-cols-4 gap-3">
                <input
                  required
                  value={invName}
                  onChange={(e) => setInvName(e.target.value)}
                  placeholder="Full Name"
                  className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                />
                <input
                  required
                  type="email"
                  value={invEmail}
                  onChange={(e) => setInvEmail(e.target.value)}
                  placeholder="Work Email"
                  className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                />
                <input
                  required
                  type="password"
                  minLength={8}
                  value={invPass}
                  onChange={(e) => setInvPass(e.target.value)}
                  placeholder="Temp Password (8+ chars)"
                  className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                />
                <select
                  value={invRole}
                  onChange={(e) => setInvRole(e.target.value as typeof invRole)}
                  className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                >
                  <option value="member">member</option>
                  <option value="org_admin">org_admin</option>
                </select>
              </div>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold cursor-pointer"
              >
                ➕ Add Team Member
              </button>
            </form>
          )}
        </div>
      )}

      {tab === 'audit' && (
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3 overflow-x-auto">
          <input
            value={auditFilter}
            onChange={(e) => setAuditFilter(e.target.value)}
            placeholder="Filter audit logs by action, actor, or details..."
            className="w-full max-w-md px-3.5 py-2 rounded-xl text-xs bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
          />
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody>
              {logs
                .filter((l) => {
                  const q = auditFilter.trim().toLowerCase();
                  if (!q) return true;
                  return (
                    l.action.toLowerCase().includes(q) ||
                    (l.actor_company || '').toLowerCase().includes(q) ||
                    (l.details || '').toLowerCase().includes(q)
                  );
                })
                .map((l) => (
                  <tr key={l.id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                    <td className="py-2 pr-3 text-slate-500 whitespace-nowrap">{formatTimeAgo(l.created_at)}</td>
                    <td className="py-2 pr-3 font-medium whitespace-nowrap">{l.actor_company || 'System'}</td>
                    <td className="py-2 pr-3 font-mono text-blue-500 whitespace-nowrap">{l.action}</td>
                    <td className="py-2 pr-3 whitespace-nowrap">{l.resource_type}</td>
                    <td className="py-2 text-slate-500">{l.details}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'admin' && isPlatformAdmin && cfg && (
        <div className="space-y-5">
          <div className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4">
            <h3 className="text-sm font-bold">Platform AI & Routing Configuration</h3>
            <div className="grid sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
                <div className="text-slate-500">Environment</div>
                <div className="font-bold mt-1">{cfg.environment}</div>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
                <div className="text-slate-500">Effective AI Mode</div>
                <div className="font-bold mt-1">{cfg.effective_ai_mode}</div>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
                <div className="text-slate-500">API Key Status</div>
                <div className="font-bold mt-1">{cfg.has_openai_key ? 'Configured ✓' : 'Missing'}</div>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
                <div className="text-slate-500">Rate Limit</div>
                <div className="font-bold mt-1">{cfg.rate_limit_max_requests} / {cfg.rate_limit_window_seconds}s</div>
              </div>
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setErr('');
                setMsg('');
                try {
                  await api.patch('/settings', {
                    ai_mode: admAiMode,
                    relevance_threshold: admThresh,
                    semantic_weight: admSemW,
                    keyword_weight: admKwW,
                    category_weight: admCatW,
                    openai_chat_model: admChatModel,
                    openai_embedding_model: admEmbModel,
                  }, auth);
                  setMsg('Runtime platform settings saved!');
                  await loadAll();
                } catch (ex) {
                  setErr(ex instanceof Error ? ex.message : 'Failed to save settings');
                }
              }}
              className="space-y-3 pt-2"
            >
              <div className="grid sm:grid-cols-4 gap-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">AI Mode</label>
                  <select
                    value={admAiMode}
                    onChange={(e) => setAdmAiMode(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                  >
                    <option value="auto">auto</option>
                    <option value="mock">mock</option>
                    <option value="openai">openai</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Threshold</label>
                  <input
                    type="number"
                    min={0.1}
                    max={0.9}
                    step={0.05}
                    value={admThresh}
                    onChange={(e) => setAdmThresh(Number(e.target.value))}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Chat Model</label>
                  <input
                    value={admChatModel}
                    onChange={(e) => setAdmChatModel(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Embedding Model</label>
                  <input
                    value={admEmbModel}
                    onChange={(e) => setAdmEmbModel(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
                  />
                </div>
              </div>
              <div className="grid sm:grid-cols-3 gap-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Semantic Weight ({admSemW})</label>
                  <input type="range" min={0} max={1} step={0.05} value={admSemW} onChange={(e) => setAdmSemW(Number(e.target.value))} className="w-full accent-blue-500" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Keyword Weight ({admKwW})</label>
                  <input type="range" min={0} max={1} step={0.05} value={admKwW} onChange={(e) => setAdmKwW(Number(e.target.value))} className="w-full accent-blue-500" />
                </div>
                <div>
                  <label className="block font-semibold text-slate-500 mb-1">Category Weight ({admCatW})</label>
                  <input type="range" min={0} max={1} step={0.05} value={admCatW} onChange={(e) => setAdmCatW(Number(e.target.value))} className="w-full accent-blue-500" />
                </div>
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold cursor-pointer">
                Save Runtime Settings
              </button>
            </form>
          </div>

          <div className="p-6 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3">
            <h3 className="text-sm font-bold">Create Organization</h3>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setErr('');
                try {
                  await api.post('/organizations', { name: newOrgName.trim(), plan_tier: newOrgPlan }, auth);
                  setNewOrgName('');
                  setMsg('Organization created!');
                  await loadAll();
                  onOrgsUpdated();
                } catch (ex) {
                  setErr(ex instanceof Error ? ex.message : 'Create organization failed');
                }
              }}
              className="flex flex-wrap gap-3 items-center text-xs"
            >
              <input
                required
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                placeholder="Organization Name"
                className="flex-1 min-w-[200px] px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
              />
              <select
                value={newOrgPlan}
                onChange={(e) => setNewOrgPlan(e.target.value as typeof newOrgPlan)}
                className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]"
              >
                <option value="free">free</option>
                <option value="pro">pro</option>
                <option value="enterprise">enterprise</option>
              </select>
              <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold cursor-pointer">
                Create Org
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
