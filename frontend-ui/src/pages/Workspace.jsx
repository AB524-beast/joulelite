import React, { useState } from 'react';
import { authApi, copilotApi, setAccessToken } from '../api';
import ResultCanvas from '../components/ResultCanvas';

export default function Workspace({ session, onLogout }) {
  const tenants = session.tenants?.length ? session.tenants : [{ tenant_code: 'ACME_CORP', role: 'owner' }];
  const [tenantCode, setTenantCode] = useState(tenants[0].tenant_code);
  const [question, setQuestion] = useState('Top 5 vendors by average delivery delayDays');
  const [messages, setMessages] = useState([]);
  const [activeResult, setActiveResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const send = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question.trim();
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setQuestion('');
    setLoading(true);
    try {
      const res = await copilotApi.ask(q, tenantCode);
      setMessages((m) => [...m, { role: 'assistant', text: res.summary || 'Query complete.', source: res.source }]);
      setActiveResult(res);
    } catch (err) {
      setMessages((m) => [...m, { role: 'assistant', text: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    await authApi.logout().catch(() => {});
    setAccessToken(null);
    onLogout();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <header style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 16px', borderBottom: '1px solid #e5e7eb' }}>
        <strong>JouleLite</strong>
        <select value={tenantCode} onChange={(e) => setTenantCode(e.target.value)}>
          {tenants.map((t) => (
            <option key={t.tenant_code} value={t.tenant_code}>{t.tenant_code} ({t.role})</option>
          ))}
        </select>
        <span style={{ marginLeft: 'auto', fontSize: 13 }}>{session.user?.email}</span>
        <button onClick={logout}>Logout</button>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: '380px 1fr', flex: 1, minHeight: 0 }}>
        <aside style={{ display: 'flex', flexDirection: 'column', borderRight: '1px solid #e5e7eb', padding: 12 }}>
          <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 10 }}>
            {messages.map((m, i) => (
              <div key={i} style={{ padding: 10, borderRadius: 8, background: m.role === 'user' ? '#eff6ff' : '#f3f4f6' }}>
                {m.source && <div style={{ fontSize: 11, color: '#0a6ed1', fontWeight: 600 }}>[{m.source}]</div>}
                <div>{m.text}</div>
              </div>
            ))}
          </div>
          <form onSubmit={send} style={{ display: 'flex', gap: 8, marginTop: 10 }}>
            <input
              style={{ flex: 1, padding: 8 }}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about vendors, stock, orders..."
            />
            <button type="submit" disabled={loading}>{loading ? '...' : 'Ask'}</button>
          </form>
        </aside>

        <main style={{ overflow: 'auto' }}>
          <ResultCanvas result={activeResult} />
        </main>
      </div>
    </div>
  );
}
