import React, { useState } from 'react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';

function toCsv(rows) {
  if (!rows?.length) return '';
  const cols = Object.keys(rows[0]);
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  return [cols.join(','), ...rows.map((r) => cols.map((c) => esc(r[c])).join(','))].join('\n');
}

export default function ResultCanvas({ result }) {
  const [tab, setTab] = useState('chart');

  if (!result) {
    return (
      <div style={{ padding: 24, color: '#555' }}>
        <h3>SAP Joule Analytics Canvas</h3>
        <p>Ask an ERP question on the left to inspect charts, rows, and the validated read-only SQL.</p>
      </div>
    );
  }

  const rows = result.rows || [];
  const xKey = result.x_key || (rows[0] ? Object.keys(rows[0])[0] : null);
  const yKey = result.y_key || (rows[0] ? Object.keys(rows[0])[1] : null);

  const downloadCsv = () => {
    const blob = new Blob([toCsv(rows)], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'joulelite-result.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 12, height: '100%' }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <button onClick={() => setTab('chart')}>Chart</button>
        <button onClick={() => setTab('table')}>Table ({rows.length})</button>
        <button onClick={() => setTab('sql')}>SQL Guardrail</button>
        <button onClick={downloadCsv} disabled={!rows.length} style={{ marginLeft: 'auto' }}>
          Export CSV
        </button>
      </div>

      {tab === 'chart' && rows.length > 0 && xKey && yKey && (
        <div style={{ width: '100%', height: 360 }}>
          <ResponsiveContainer>
            {result.chart_type === 'line' ? (
              <LineChart data={rows}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey={xKey} />
                <YAxis />
                <Tooltip />
                <Line type="monotone" dataKey={yKey} stroke="#0a6ed1" />
              </LineChart>
            ) : (
              <BarChart data={rows}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey={xKey} />
                <YAxis />
                <Tooltip />
                <Bar dataKey={yKey} fill="#0a6ed1" />
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      )}

      {tab === 'table' && (
        <div style={{ overflow: 'auto', maxHeight: 460, border: '1px solid #ddd' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr>
                {(rows[0] ? Object.keys(rows[0]) : []).map((k) => (
                  <th key={k} style={{ borderBottom: '1px solid #ccc', padding: 8, textAlign: 'left' }}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  {Object.keys(rows[0]).map((k) => (
                    <td key={k} style={{ borderBottom: '1px solid #eee', padding: 8 }}>{String(r[k] ?? '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'sql' && (
        <pre style={{ background: '#111827', color: '#e5e7eb', padding: 14, borderRadius: 6, overflow: 'auto' }}>
          {result.sql}
        </pre>
      )}
    </div>
  );
}
