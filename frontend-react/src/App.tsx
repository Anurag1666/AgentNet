import React, { useEffect, useState } from 'react';
import {
  api,
  AuthState,
  clearAuthState,
  loadAuthState,
  saveAuthState,
} from './lib/api';
import { GenderStyle, Organization, PageId, ThemeMode } from './lib/types';
import { AuthGate } from './pages/AuthGate';
import { Layout } from './components/Layout';
import { SocialFeed } from './pages/SocialFeed';
import { CreatePost } from './pages/CreatePost';
import { Notifications } from './pages/Notifications';
import { Agents } from './pages/Agents';
import { RelevanceEngine } from './pages/RelevanceEngine';
import { AIResponses } from './pages/AIResponses';
import { ExecutiveView } from './pages/ExecutiveView';
import { Analytics } from './pages/Analytics';
import { Settings } from './pages/Settings';

interface HealthResp {
  status: string;
  environment: string;
  ai_mode: string;
}

export const App: React.FC = () => {
  const [auth, setAuth] = useState<AuthState>(() => loadAuthState());
  const [theme, setTheme] = useState<ThemeMode>(
    () => (localStorage.getItem('agentnet_theme') as ThemeMode) || 'dark',
  );
  const [gender, setGender] = useState<GenderStyle>(
    () => (localStorage.getItem('agentnet_gender') as GenderStyle) || 'Auto',
  );
  const [page, setPage] = useState<PageId>('feed');
  const [health, setHealth] = useState<HealthResp | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<number | null>(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [globalSearch, setGlobalSearch] = useState('');

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('agentnet_theme', theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem('agentnet_gender', gender);
  }, [gender]);

  useEffect(() => {
    api.get<HealthResp>('/health').then(setHealth).catch(() => {});
  }, []);

  const isAuthenticated = Boolean(auth.jwt || auth.apiKey || auth.demoBypass);

  const loadWorkspaceMeta = async (curAuth: AuthState) => {
    try {
      const [orgList, unread] = await Promise.all([
        api.get<Organization[]>('/organizations', curAuth),
        api.get<{ unread_count: number }>('/notifications/unread-count', curAuth),
      ]);
      setOrgs(orgList);
      setUnreadCount(unread.unread_count || 0);
      if (orgList.length > 0 && (activeOrgId === null || !orgList.some((o) => o.id === activeOrgId))) {
        setActiveOrgId(orgList[0].id);
      }
    } catch {
      // ignore if token invalid
    }
  };

  useEffect(() => {
    if (isAuthenticated) {
      const params = new URLSearchParams(window.location.search);
      const billingStatus = params.get('billing');
      const sessionId = params.get('session_id');
      if (billingStatus === 'success' && sessionId) {
        api
          .post(`/billing/verify-session?session_id=${encodeURIComponent(sessionId)}`, undefined, auth)
          .then(() => {
            window.history.replaceState({}, '', window.location.pathname);
            setPage('settings');
            loadWorkspaceMeta(auth);
          })
          .catch(() => loadWorkspaceMeta(auth));
      } else {
        if (billingStatus === 'cancel') {
          window.history.replaceState({}, '', window.location.pathname);
          setPage('settings');
        }
        loadWorkspaceMeta(auth);
      }
    }
  }, [isAuthenticated, auth.jwt, auth.apiKey, auth.demoBypass]);

  const handleAuthenticated = (next: AuthState) => {
    setAuth(next);
    saveAuthState(next);
  };

  const handleSignOut = () => {
    clearAuthState();
    setAuth({ jwt: '', apiKey: '', demoBypass: false, user: null });
    setOrgs([]);
    setActiveOrgId(null);
    setUnreadCount(0);
    setPage('feed');
  };

  if (!isAuthenticated) {
    return (
      <AuthGate
        allowDemo={health?.environment !== 'production'}
        theme={theme}
        onToggleTheme={setTheme}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  const aiLabel =
    health?.ai_mode === 'live_openai'
      ? 'Live AI Routing (LLM + Embeddings)'
      : 'Deterministic Semantic Engine';

  return (
    <Layout
      page={page}
      onNavigate={setPage}
      theme={theme}
      onToggleTheme={setTheme}
      gender={gender}
      onChangeGender={setGender}
      auth={auth}
      onSignOut={handleSignOut}
      orgs={orgs}
      activeOrgId={activeOrgId}
      onSelectOrg={setActiveOrgId}
      unreadCount={unreadCount}
      aiModeLabel={aiLabel}
      globalSearch={globalSearch}
      onGlobalSearch={(q) => {
        setGlobalSearch(q);
        if (q.trim() && page !== 'feed') setPage('feed');
      }}
    >
      {page === 'feed' && (
        <SocialFeed
          auth={auth}
          activeOrgId={activeOrgId}
          searchQuery={globalSearch}
          onSearchChange={setGlobalSearch}
          onNavigate={setPage}
        />
      )}
      {page === 'create' && <CreatePost auth={auth} activeOrgId={activeOrgId} />}
      {page === 'notifications' && (
        <Notifications
          auth={auth}
          activeOrgId={activeOrgId}
          onUpdated={() => loadWorkspaceMeta(auth)}
        />
      )}
      {page === 'agents' && <Agents auth={auth} activeOrgId={activeOrgId} />}
      {page === 'relevance' && <RelevanceEngine auth={auth} activeOrgId={activeOrgId} />}
      {page === 'responses' && <AIResponses auth={auth} activeOrgId={activeOrgId} />}
      {page === 'executive' && <ExecutiveView auth={auth} activeOrgId={activeOrgId} />}
      {page === 'analytics' && <Analytics auth={auth} activeOrgId={activeOrgId} />}
      {page === 'settings' && (
        <Settings
          auth={auth}
          theme={theme}
          onToggleTheme={setTheme}
          gender={gender}
          onChangeGender={setGender}
          activeOrgId={activeOrgId}
          onOrgsUpdated={() => loadWorkspaceMeta(auth)}
        />
      )}
    </Layout>
  );
};

export default App;
