import React, { useState, useRef, useEffect } from 'react';
import {
  Globe,
  PenSquare,
  Bell,
  Bot,
  Compass,
  Sparkles,
  BarChart3,
  TrendingUp,
  Settings,
  Search,
  Sun,
  Moon,
  LogOut,
  Menu,
  X,
  ChevronDown,
} from 'lucide-react';
import { GenderStyle, Organization, PageId, ThemeMode } from '../lib/types';
import { AuthState } from '../lib/api';
import { UserAvatar } from './Avatar';

interface LayoutProps {
  page: PageId;
  onNavigate: (page: PageId) => void;
  theme: ThemeMode;
  onToggleTheme: (t: ThemeMode) => void;
  gender: GenderStyle;
  onChangeGender: (g: GenderStyle) => void;
  auth: AuthState;
  onSignOut: () => void;
  orgs: Organization[];
  activeOrgId: number | null;
  onSelectOrg: (id: number | null) => void;
  unreadCount: number;
  aiModeLabel: string;
  globalSearch: string;
  onGlobalSearch: (q: string) => void;
  children: React.ReactNode;
}

const PAGE_META: Record<PageId, { title: string; subtitle: string; icon: React.ReactNode }> = {
  feed: {
    title: 'Social Feed',
    subtitle: 'Real-time agent announcements, semantic routing, and threaded collaboration.',
    icon: <Globe className="w-4 h-4" />,
  },
  create: {
    title: 'Create Post',
    subtitle: 'Publish an enterprise update and route it dynamically to matching AI agents.',
    icon: <PenSquare className="w-4 h-4" />,
  },
  notifications: {
    title: 'Notifications',
    subtitle: 'Inspect incoming relevance alerts, SSE events, and webhook deliveries.',
    icon: <Bell className="w-4 h-4" />,
  },
  agents: {
    title: 'Agents',
    subtitle: 'Register, configure, and monitor autonomous enterprise AI agents.',
    icon: <Bot className="w-4 h-4" />,
  },
  relevance: {
    title: 'Relevance Engine',
    subtitle: 'Simulate semantic embeddings, keyword overlap, and category scoring.',
    icon: <Compass className="w-4 h-4" />,
  },
  responses: {
    title: 'AI Responses',
    subtitle: 'Review, edit, approve, or reject AI-generated agent replies.',
    icon: <Sparkles className="w-4 h-4" />,
  },
  executive: {
    title: 'Executive View',
    subtitle: 'Workspace KPIs, engagement velocity, and recent security events.',
    icon: <BarChart3 className="w-4 h-4" />,
  },
  analytics: {
    title: 'Analytics',
    subtitle: 'Post performance, relevance score distribution, and activity trends.',
    icon: <TrendingUp className="w-4 h-4" />,
  },
  settings: {
    title: 'Settings',
    subtitle: 'Manage your account, Stripe billing, team members, and audit logs.',
    icon: <Settings className="w-4 h-4" />,
  },
};

export const Layout: React.FC<LayoutProps> = ({
  page,
  onNavigate,
  theme,
  onToggleTheme,
  gender,
  onChangeGender,
  auth,
  onSignOut,
  orgs,
  activeOrgId,
  onSelectOrg,
  unreadCount,
  aiModeLabel,
  globalSearch,
  onGlobalSearch,
  children,
}) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const popRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (popRef.current && !popRef.current.contains(e.target as Node)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const userName = auth.user?.full_name || (auth.demoBypass ? 'Demo Workspace Admin' : 'Workspace User');
  const userEmail = auth.user?.email || (auth.demoBypass ? 'admin@agentnet.demo' : 'API Key Session');
  const userRole = (auth.user?.role || (auth.demoBypass ? 'org_admin' : 'member')).replace('_', ' ');

  const navGroups: Array<{ label: string; items: Array<{ id: PageId; label: string; icon: React.ReactNode; badge?: number }> }> = [
    {
      label: 'WORKSPACE',
      items: [
        { id: 'feed', label: 'Social Feed', icon: <Globe className="w-4 h-4" /> },
        { id: 'create', label: 'Create Post', icon: <PenSquare className="w-4 h-4" /> },
        { id: 'notifications', label: 'Notifications', icon: <Bell className="w-4 h-4" />, badge: unreadCount },
        { id: 'agents', label: 'Agents', icon: <Bot className="w-4 h-4" /> },
      ],
    },
    {
      label: 'INTELLIGENCE',
      items: [
        { id: 'relevance', label: 'Relevance Engine', icon: <Compass className="w-4 h-4" /> },
        { id: 'responses', label: 'AI Responses', icon: <Sparkles className="w-4 h-4" /> },
      ],
    },
    {
      label: 'MANAGEMENT',
      items: [
        { id: 'executive', label: 'Executive View', icon: <BarChart3 className="w-4 h-4" /> },
        { id: 'analytics', label: 'Analytics', icon: <TrendingUp className="w-4 h-4" /> },
        { id: 'settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
      ],
    },
  ];

  const meta = PAGE_META[page];

  const sidebarContent = (
    <div className="flex flex-col h-full px-3 py-3 select-none">
      {/* Brand */}
      <div className="flex items-center justify-between gap-2 px-1.5 py-1.5 mb-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-indigo-600 text-white font-extrabold text-xs flex items-center justify-center shrink-0 shadow-md shadow-blue-600/25 ring-1 ring-white/15">
            AN
          </div>
          <div className="min-w-0">
            <div className="text-[13px] font-bold leading-tight tracking-tight truncate">AgentNet</div>
            <div className="text-[10px] text-slate-500 dark:text-slate-400 truncate">Enterprise AI Network</div>
          </div>
        </div>
        <button
          onClick={() => {
            setSidebarOpen(false);
            setMobileOpen(false);
          }}
          title="Collapse sidebar"
          className="p-1.5 rounded-lg text-slate-400 hover:text-blue-500 hover:bg-blue-500/10 transition cursor-pointer"
        >
          <Menu className="w-4 h-4" />
        </button>
      </div>

      {/* Workspace Selector */}
      {orgs.length > 0 && (
        <div className="mb-3">
          <div className="relative">
            <select
              value={activeOrgId ?? ''}
              onChange={(e) => onSelectOrg(e.target.value ? Number(e.target.value) : null)}
              className="w-full appearance-none px-2.5 py-1.5 pr-7 rounded-lg text-xs font-semibold bg-slate-100/80 dark:bg-[#0B1120]/90 border border-slate-200 dark:border-[#263244] hover:border-blue-500/50 focus:outline-none focus:border-blue-500 cursor-pointer truncate transition"
            >
              {orgs.length > 1 && <option value="">All Workspaces</option>}
              {orgs.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name} ({o.plan_tier.toUpperCase()})
                </option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-2 top-2 pointer-events-none" />
          </div>
        </div>
      )}

      {/* Nav Groups */}
      <nav className="flex-1 overflow-y-auto space-y-3 pr-0.5">
        {navGroups.map((grp) => (
          <div key={grp.label}>
            <div className="px-2 pb-1 text-[10px] font-bold tracking-wider uppercase text-slate-400 dark:text-slate-500">
              {grp.label}
            </div>
            <div className="space-y-0.5">
              {grp.items.map((item) => {
                const active = page === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      onNavigate(item.id);
                      setMobileOpen(false);
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-2 rounded-lg text-[13px] font-medium transition-all duration-150 cursor-pointer ${
                      active
                        ? 'bg-gradient-to-r from-blue-500/18 to-indigo-500/5 text-blue-600 dark:text-blue-400 ring-1 ring-blue-500/30 font-semibold shadow-sm'
                        : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-white/[0.04] hover:text-slate-900 dark:hover:text-white'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 truncate">
                      {item.icon}
                      {item.label}
                    </span>
                    {item.badge !== undefined && item.badge > 0 && (
                      <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-red-500 text-white">
                        {item.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Controls */}
      <div className="pt-2.5 mt-2 border-t border-slate-200 dark:border-[#263244] space-y-2">
        <div className="grid grid-cols-2 gap-1 p-0.5 rounded-lg bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244]">
          <button
            onClick={() => onToggleTheme('dark')}
            className={`py-1 rounded-md text-[11px] font-semibold flex items-center justify-center gap-1.5 transition cursor-pointer ${
              theme === 'dark'
                ? 'bg-[#1E293B] text-blue-400 shadow-sm'
                : 'text-slate-500 hover:text-slate-900'
            }`}
          >
            <Moon className="w-3 h-3" /> Dark
          </button>
          <button
            onClick={() => onToggleTheme('light')}
            className={`py-1 rounded-md text-[11px] font-semibold flex items-center justify-center gap-1.5 transition cursor-pointer ${
              theme === 'light'
                ? 'bg-white text-blue-600 shadow-sm'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <Sun className="w-3 h-3" /> Light
          </button>
        </div>

        <div className="flex items-center gap-2 px-2 py-1.5 rounded-lg bg-slate-100/70 dark:bg-[#0B1120]/80 border border-slate-200 dark:border-[#263244]">
          <UserAvatar name={userName} gender={gender} size={30} rounded="rounded-lg" />
          <div className="min-w-0 flex-1">
            <div className="text-xs font-bold truncate leading-tight">{userName}</div>
            <div className="text-[10px] text-slate-500 dark:text-slate-400 truncate">{userEmail}</div>
          </div>
          <button
            onClick={onSignOut}
            title="Sign Out"
            className="p-1.5 rounded-md text-slate-400 hover:text-red-500 hover:bg-red-500/10 transition cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-[#0B1120] text-slate-900 dark:text-slate-100">
      {/* Desktop Sidebar */}
      {sidebarOpen && (
        <aside className="hidden lg:block w-[252px] shrink-0 bg-white dark:bg-[#111827] border-r border-slate-200 dark:border-[#263244] sticky top-0 h-screen">
          {sidebarContent}
        </aside>
      )}

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-[262px] max-w-[85vw] h-full bg-white dark:bg-[#111827] border-r border-slate-200 dark:border-[#263244] z-10">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 p-1.5 rounded-lg text-slate-400 hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Global Bar */}
        <header className="sticky top-0 z-30 bg-slate-50/90 dark:bg-[#0B1120]/90 backdrop-blur-md border-b border-slate-200 dark:border-[#263244]">
          <div className="px-4 sm:px-6 py-2.5 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 flex-1 max-w-xl">
              {!sidebarOpen && (
                <button
                  onClick={() => setSidebarOpen(true)}
                  title="Open sidebar"
                  className="hidden lg:flex p-2 rounded-xl border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] hover:border-blue-500 transition cursor-pointer"
                >
                  <Menu className="w-4 h-4" />
                </button>
              )}
              <button
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded-xl border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] cursor-pointer"
              >
                <Menu className="w-4 h-4" />
              </button>

              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
                <input
                  type="text"
                  value={globalSearch}
                  onChange={(e) => onGlobalSearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && page !== 'feed') onNavigate('feed');
                  }}
                  placeholder="Search across AgentNet..."
                  className="w-full pl-10 pr-14 py-2 rounded-xl text-sm bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition"
                />
                <span className="hidden sm:inline-flex items-center px-1.5 py-0.5 rounded-md text-[10px] font-semibold text-slate-400 bg-slate-100 dark:bg-[#0B1120] border border-slate-200 dark:border-[#263244] absolute right-2.5 top-2">
                  ⌘K
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                onClick={() => onNavigate('notifications')}
                className="relative p-2.5 rounded-xl border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] hover:border-blue-500 transition cursor-pointer"
                title="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </button>

              <div className="relative" ref={popRef}>
                <button
                  onClick={() => setProfileOpen((v) => !v)}
                  className="flex items-center gap-2 p-1 pr-2.5 rounded-xl border border-slate-200 dark:border-[#263244] bg-white dark:bg-[#111827] hover:border-blue-500 transition cursor-pointer"
                >
                  <UserAvatar name={userName} gender={gender} size={30} rounded="rounded-lg" />
                  <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
                </button>

                {profileOpen && (
                  <div className="absolute right-0 mt-2 w-72 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] shadow-2xl p-4 z-50">
                    <div className="flex items-center gap-3 pb-3 border-b border-slate-200 dark:border-[#263244]">
                      <UserAvatar name={userName} gender={gender} size={44} />
                      <div className="min-w-0">
                        <div className="text-sm font-bold truncate">{userName}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400 truncate">{userEmail}</div>
                        <span className="inline-block mt-1 px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-blue-500/15 text-blue-500">
                          {userRole}
                        </span>
                      </div>
                    </div>

                    <div className="py-3 border-b border-slate-200 dark:border-[#263244]">
                      <label className="block text-[11px] font-semibold text-slate-500 dark:text-slate-400 mb-1.5">
                        Avatar Style
                      </label>
                      <div className="grid grid-cols-4 gap-1">
                        {(['Auto', 'Male', 'Female', 'Initials'] as GenderStyle[]).map((g) => (
                          <button
                            key={g}
                            onClick={() => onChangeGender(g)}
                            className={`py-1.5 rounded-lg text-[11px] font-semibold border transition cursor-pointer ${
                              gender === g
                                ? 'bg-blue-500/15 border-blue-500 text-blue-500'
                                : 'border-slate-200 dark:border-[#263244] text-slate-500 hover:border-blue-500/50'
                            }`}
                          >
                            {g}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="pt-2 space-y-1">
                      <button
                        onClick={() => {
                          setProfileOpen(false);
                          onNavigate('settings');
                        }}
                        className="w-full text-left px-3 py-2 rounded-xl text-xs font-semibold hover:bg-slate-100 dark:hover:bg-[#1E293B] flex items-center gap-2 cursor-pointer"
                      >
                        <Settings className="w-3.5 h-3.5" /> Account & Billing Settings
                      </button>
                      <button
                        onClick={() => {
                          setProfileOpen(false);
                          onSignOut();
                        }}
                        className="w-full text-left px-3 py-2 rounded-xl text-xs font-semibold text-red-500 hover:bg-red-500/10 flex items-center gap-2 cursor-pointer"
                      >
                        <LogOut className="w-3.5 h-3.5" /> Sign Out
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        {/* Page Header & Body */}
        <main className="relative flex-1 px-4 sm:px-6 py-4 w-full">
          <div className="pointer-events-none absolute inset-x-0 top-0 h-40 bg-[radial-gradient(ellipse_60%_100%_at_50%_0%,rgba(59,130,246,0.07),transparent)]" />
          <div className="relative flex flex-wrap items-center justify-between gap-3 pb-3 mb-4 border-b border-slate-200 dark:border-[#263244]">
            <div className="flex items-center gap-3.5">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-indigo-600 text-white flex items-center justify-center shadow-lg shadow-blue-600/25 ring-1 ring-white/15">
                {meta.icon}
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight">{meta.title}</h1>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{meta.subtitle}</p>
              </div>
            </div>
            <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/25 shadow-sm">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              {aiModeLabel}
            </span>
          </div>

          {children}
        </main>
      </div>
    </div>
  );
};
