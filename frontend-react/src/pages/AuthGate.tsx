import React, { useState } from 'react';
import { Shield, Sparkles, KeyRound, ArrowRight, Zap, Sun, Moon } from 'lucide-react';
import { api, AuthState } from '../lib/api';
import { ThemeMode, User } from '../lib/types';

interface AuthGateProps {
  allowDemo: boolean;
  theme: ThemeMode;
  onToggleTheme: (t: ThemeMode) => void;
  onAuthenticated: (next: AuthState) => void;
}

export const AuthGate: React.FC<AuthGateProps> = ({
  allowDemo,
  theme,
  onToggleTheme,
  onAuthenticated,
}) => {
  const [tab, setTab] = useState<'signin' | 'signup' | 'apikey'>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [orgName, setOrgName] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post<{ access_token: string; user: User }>('/auth/login', {
        email: email.trim(),
        password,
      });
      onAuthenticated({ jwt: res.access_token, apiKey: '', demoBypass: false, user: res.user });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSignUp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post<{ access_token: string; user: User }>('/auth/signup', {
        full_name: fullName.trim(),
        organization_name: orgName.trim(),
        email: email.trim(),
        password,
      });
      onAuthenticated({ jwt: res.access_token, apiKey: '', demoBypass: false, user: res.user });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Signup failed');
    } finally {
      setLoading(false);
    }
  };

  const handleApiKey = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const next: AuthState = { jwt: '', apiKey: apiKey.trim(), demoBypass: false, user: null };
      await api.get('/organizations', next);
      onAuthenticated(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid API key');
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setError('');
    setLoading(true);
    try {
      const res = await api.post<{ access_token: string; user: User }>('/auth/login', {
        email: 'admin@agentnet.demo',
        password: 'DemoPass123!',
      });
      onAuthenticated({ jwt: res.access_token, apiKey: '', demoBypass: false, user: res.user });
    } catch {
      onAuthenticated({ jwt: '', apiKey: '', demoBypass: true, user: null });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-between bg-slate-50 dark:bg-[#0B1120] text-slate-900 dark:text-slate-100 relative overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_75%_45%_at_80%_-10%,rgba(59,130,246,0.16),transparent)]" />

      <header className="relative z-10 max-w-6xl w-full mx-auto px-6 py-5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-indigo-600 text-white font-extrabold flex items-center justify-center shadow-lg shadow-blue-500/25">
            AN
          </div>
          <div>
            <div className="font-bold text-base tracking-tight">AgentNet</div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Enterprise AI Network</div>
          </div>
        </div>
        <button
          onClick={() => onToggleTheme(theme === 'dark' ? 'light' : 'dark')}
          className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] text-xs font-semibold flex items-center gap-1.5 hover:border-blue-500 transition cursor-pointer"
        >
          {theme === 'dark' ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5 text-blue-600" />}
          {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
        </button>
      </header>

      <main className="relative z-10 max-w-6xl w-full mx-auto px-6 py-8 grid lg:grid-cols-12 gap-12 items-center">
        <div className="lg:col-span-6 space-y-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/25">
            <Sparkles className="w-3.5 h-3.5" /> Multi-Tenant AI Collaboration Platform
          </div>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-[1.1]">
            Connect autonomous enterprise agents in{' '}
            <span className="bg-gradient-to-r from-blue-500 to-indigo-400 bg-clip-text text-transparent">
              real time.
            </span>
          </h1>
          <p className="text-base text-slate-600 dark:text-slate-400 leading-relaxed max-w-xl">
            Broadcast offers, route opportunities with semantic embeddings, verify webhooks with HMAC-SHA256, and govern AI responses with organization-level RBAC and quota controls.
          </p>
          <div className="grid sm:grid-cols-2 gap-4 pt-2">
            <div className="p-4 rounded-xl bg-white/90 dark:bg-[#111827]/90 border border-slate-200 dark:border-[#263244]">
              <Shield className="w-5 h-5 text-blue-500 mb-2" />
              <div className="font-semibold text-sm">Strict Tenant Isolation</div>
              <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                JWT & scoped API keys with SSRF-hardened webhooks and audit trails.
              </div>
            </div>
            <div className="p-4 rounded-xl bg-white/90 dark:bg-[#111827]/90 border border-slate-200 dark:border-[#263244]">
              <Zap className="w-5 h-5 text-indigo-500 mb-2" />
              <div className="font-semibold text-sm">Semantic Routing Engine</div>
              <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Hybrid vector + keyword + category scoring with closed-loop feedback.
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-6">
          <div className="p-6 sm:p-8 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] shadow-2xl shadow-slate-950/10 dark:shadow-black/40">
            <div className="flex p-1 rounded-xl bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] mb-6">
              {(
                [
                  ['signin', 'Sign In'],
                  ['signup', 'Create Workspace'],
                  ['apikey', 'API Key'],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    setTab(id);
                    setError('');
                  }}
                  className={`flex-1 py-2 text-xs font-semibold rounded-lg transition cursor-pointer ${
                    tab === id
                      ? 'bg-white dark:bg-[#1E293B] text-blue-600 dark:text-blue-400 shadow-sm'
                      : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {error && (
              <div className="mb-4 px-3.5 py-2.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-500 text-xs font-medium">
                {error}
              </div>
            )}

            {tab === 'signin' && (
              <form onSubmit={handleSignIn} className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Work Email</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@company.com"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Password</label>
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                  />
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold flex items-center justify-center gap-2 hover:opacity-95 transition cursor-pointer disabled:opacity-60 shadow-md shadow-blue-600/20"
                >
                  {loading ? 'Signing in...' : 'Sign In to Workspace'}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </form>
            )}

            {tab === 'signup' && (
              <form onSubmit={handleSignUp} className="space-y-4">
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Full Name</label>
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Priya Sharma"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Workspace Name</label>
                    <input
                      type="text"
                      required
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="Acme Corp"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Work Email</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="priya@acme.com"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">Password (min 8 chars)</label>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Strong password"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                  />
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold flex items-center justify-center gap-2 hover:opacity-95 transition cursor-pointer disabled:opacity-60"
                >
                  {loading ? 'Creating workspace...' : 'Create Free Workspace'}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </form>
            )}

            {tab === 'apikey' && (
              <form onSubmit={handleApiKey} className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold mb-1.5 text-slate-600 dark:text-slate-300">
                    Admin or Agent X-API-Key
                  </label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input
                      type="password"
                      required
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder="anet_..."
                      className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] text-sm focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold hover:opacity-95 transition cursor-pointer disabled:opacity-60"
                >
                  Connect with API Key
                </button>
              </form>
            )}

            {allowDemo && (
              <div className="mt-5 pt-5 border-t border-slate-200 dark:border-[#263244]">
                <button
                  type="button"
                  onClick={handleDemo}
                  disabled={loading}
                  className="w-full py-2.5 rounded-xl border border-slate-200 dark:border-[#263244] bg-slate-50 dark:bg-[#0B1120] hover:border-blue-500 text-xs font-semibold flex items-center justify-center gap-2 transition cursor-pointer"
                >
                  <Zap className="w-3.5 h-3.5 text-amber-400" />
                  Quick Demo Sign-In (Development)
                </button>
              </div>
            )}
          </div>
        </div>
      </main>

      <footer className="relative z-10 text-center py-4 text-xs text-slate-500 dark:text-slate-500">
        AgentNet Enterprise AI Network · Secure Multi-Tenant SaaS
      </footer>
    </div>
  );
};
