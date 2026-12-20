import React, { useState } from 'react';
import { authApi, setAccessToken } from '../api';

export default function AuthGate({ onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantCode, setTenantCode] = useState('ACME_CORP');
  const [token, setToken] = useState(() => new URLSearchParams(window.location.search).get('verify_token') || '');
  const [msg, setMsg] = useState('');
  const [devUrl, setDevUrl] = useState('');
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    setLoading(true);
    try {
      if (mode === 'signup') {
        const res = await authApi.signup(email, password, tenantCode);
        setMsg(res.message);
        setDevUrl(res.dev_verify_url || '');
        setMode('verify');
      } else if (mode === 'verify') {
        await authApi.verifyEmail(token);
        setMsg('Email verified. Sign in to open JouleLite.');
        setMode('login');
      } else {
        const res = await authApi.login(email, password);
        setAccessToken(res.access_token);
        onAuthenticated(res);
      }
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 420, margin: '80px auto', padding: 28, border: '1px solid #d1d5db', borderRadius: 10 }}>
      <h2 style={{ marginTop: 0 }}>JouleLite ERP Copilot</h2>
      <p style={{ color: '#4b5563', fontSize: 14 }}>Sign in or verify your email before accessing the workspace.</p>

      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        <button type="button" onClick={() => setMode('login')}>Login</button>
        <button type="button" onClick={() => setMode('signup')}>Sign Up</button>
        <button type="button" onClick={() => setMode('verify')}>Verify Email</button>
      </div>

      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {mode !== 'verify' && (
          <>
            <input type="email" required placeholder="Work email" value={email} onChange={(e) => setEmail(e.target.value)} />
            <input type="password" required minLength={10} placeholder="Password (10+ chars)" value={password} onChange={(e) => setPassword(e.target.value)} />
          </>
        )}
        {mode === 'signup' && (
          <select value={tenantCode} onChange={(e) => setTenantCode(e.target.value)}>
            <option value="ACME_CORP">ACME_CORP</option>
            <option value="GLOBEX_IND">GLOBEX_IND</option>
          </select>
        )}
        {mode === 'verify' && (
          <input type="text" required placeholder="Verification token" value={token} onChange={(e) => setToken(e.target.value)} />
        )}
        <button type="submit" disabled={loading}>{loading ? 'Working...' : 'Continue'}</button>
      </form>

      {devUrl && (
        <p style={{ fontSize: 12, wordBreak: 'break-all', marginTop: 10 }}>
          Dev verify link: <a href={devUrl}>{devUrl}</a>
        </p>
      )}
      {msg && <p style={{ color: '#065f46', marginTop: 10 }}>{msg}</p>}
      {err && <p style={{ color: '#991b1b', marginTop: 10 }}>{err}</p>}
    </div>
  );
}
