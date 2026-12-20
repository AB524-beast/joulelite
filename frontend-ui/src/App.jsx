import React, { useEffect, useState } from 'react';
import { authApi, setAccessToken } from './api';
import AuthGate from './pages/AuthGate';
import Workspace from './pages/Workspace';

export default function App() {
  const [session, setSession] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    authApi
      .refresh()
      .then((res) => {
        setAccessToken(res.access_token);
        setSession({ user: res.user || {}, tenants: res.tenants || [] });
      })
      .catch(() => setSession(null))
      .finally(() => setChecking(false));
  }, []);

  if (checking) return <div style={{ padding: 40 }}>Checking session...</div>;
  if (!session) return <AuthGate onAuthenticated={(res) => setSession(res)} />;
  return <Workspace session={session} onLogout={() => setSession(null)} />;
}
