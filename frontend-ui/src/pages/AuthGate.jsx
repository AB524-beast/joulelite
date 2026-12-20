import React, { useState } from "react";

async function postAuthJson(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || `Request failed (${res.status})`);
  }
  return data;
}

export default function AuthGate({ onAuthenticated }) {
  const initialToken = new URLSearchParams(window.location.search).get("reset_token") || "";
  const [mode, setMode] = useState(initialToken ? "reset" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenantCode, setTenantCode] = useState("ACME_CORP");
  const [resetToken, setResetToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleAuthSubmit(e) {
    e.preventDefault();
    setError("");
    setStatus("");
    setLoading(true);
    try {
      if (mode === "signup") {
        const data = await postAuthJson("/auth/signup", {
          email,
          password,
          tenant_code: tenantCode,
        });
        setStatus(data.message || "Verification email sent. Check Spam if using free SMTP.");
      } else {
        const data = await postAuthJson("/auth/login", { email, password });
        if (onAuthenticated) onAuthenticated(data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleForgotSubmit(e) {
    e.preventDefault();
    setError("");
    setStatus("");
    setLoading(true);
    try {
      const data = await postAuthJson("/auth/forgot-password", { email });
      setStatus((data.message || "Reset link sent.") + " Check Spam if using free SMTP.");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleResetSubmit(e) {
    e.preventDefault();
    setError("");
    setStatus("");
    setLoading(true);
    try {
      await postAuthJson("/auth/reset-password", {
        token: resetToken,
        new_password: newPassword,
      });
      window.history.replaceState({}, "", window.location.pathname);
      setResetToken("");
      setNewPassword("");
      setMode("login");
      setStatus("Password updated. Sign in with your new password.");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto mt-16 max-w-md rounded-xl border border-slate-700 bg-slate-900 p-6 text-slate-100 shadow-xl">
      <h2 className="text-lg font-semibold">JouleLite Access</h2>
      <div className="mt-3 flex gap-3 text-xs">
        <button type="button" onClick={() => setMode("login")} className="underline">Login</button>
        <button type="button" onClick={() => setMode("signup")} className="underline">Sign up</button>
        <button type="button" onClick={() => setMode("forgot")} className="underline">Forgot password</button>
        <button type="button" onClick={() => setMode("reset")} className="underline">Reset token</button>
      </div>

      {(mode === "login" || mode === "signup") && (
        <form onSubmit={handleAuthSubmit} className="mt-4 space-y-3 text-sm">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Work email"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
          />
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (8+ chars)"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
          />
          {mode === "signup" && (
            <input
              type="text"
              value={tenantCode}
              onChange={(e) => setTenantCode(e.target.value)}
              placeholder="Tenant code (e.g. ACME_CORP)"
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
            />
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
          >
            {loading ? "Working..." : mode === "signup" ? "Create account" : "Sign in"}
          </button>
        </form>
      )}

      {mode === "forgot" && (
        <form onSubmit={handleForgotSubmit} className="mt-4 space-y-3 text-sm">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Account email"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
          />
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
          >
            {loading ? "Sending..." : "Send reset link"}
          </button>
        </form>
      )}

      {mode === "reset" && (
        <form onSubmit={handleResetSubmit} className="mt-4 space-y-3 text-sm">
          <input
            type="text"
            required
            value={resetToken}
            onChange={(e) => setResetToken(e.target.value)}
            placeholder="Reset token"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
          />
          <input
            type="password"
            required
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="New password (8+ chars)"
            className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2"
          />
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
          >
            {loading ? "Updating..." : "Update password"}
          </button>
        </form>
      )}

      {status && <p className="mt-3 text-xs text-emerald-300">{status}</p>}
      {error && <p className="mt-3 text-xs text-rose-400">{error}</p>}
    </div>
  );
}
