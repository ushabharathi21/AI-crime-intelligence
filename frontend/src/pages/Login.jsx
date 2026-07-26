import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { ShieldCheck, Lock, User, AlertCircle, Zap, FlaskConical } from 'lucide-react';
import { useAuth } from '../App';

const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true';

// These EXACTLY match the usernames seeded in seed.py — do not change labels
// without also changing seed.py + deleting the DB to reseed.
const DEMO_ACCOUNTS = [
  {
    label: 'SCRB Admin',
    username: 'scrb_admin',
    password: 'KspPassword123!',
    color: 'bg-gov-navy',
    desc: 'State-wide access',
  },
  {
    label: 'District Officer',
    username: 'district_officer',
    password: 'KspPassword123!',
    color: 'bg-slate-700',
    desc: 'Bengaluru Urban',
  },
  {
    label: 'Investigator',
    username: 'investigator',
    password: 'KspPassword123!',
    color: 'bg-slate-600',
    desc: 'Assigned cases only',
  },
  {
    label: 'Station Officer',
    username: 'station_officer',
    password: 'KspPassword123!',
    color: 'bg-amber-700',
    desc: 'Koramangala PS',
  },
];

export default function Login() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError]       = useState('');
  const [loading, setLoading]   = useState(false);
  const { setPendingSession }   = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await axios.post('/auth/login', { username, password });
      setPendingSession({
        token:    res.data.pending_session_token,
        email:    res.data.masked_email,
        phone:    res.data.masked_phone,
        username: username,
      });
      navigate('/login/otp');
    } catch (err) {
      if (err.response?.data?.detail) {
        setError(err.response.data.detail);
      } else if (err.code === 'ERR_NETWORK') {
        setError('Cannot reach the backend server. Make sure uvicorn is running on port 8000.');
      } else if (err.request) {
        setError('No response from server — backend may be starting up. Retry in a moment.');
      } else {
        setError(`Unexpected error: ${err.message}`);
      }
    } finally {
      setLoading(false);
    }
  };

  // Fills the form AND immediately submits — judges click once
  const fillDemo = (acct) => {
    setUsername(acct.username);
    setPassword(acct.password);
    setError('');
  };

  return (
    /* Full-page scrollable wrapper — min-h-screen ensures bg fills short content,
       overflow-y-auto ensures long content can scroll on very small screens. */
    <div
      className="relative min-h-screen bg-gov-bg font-sans overflow-y-auto"
      style={{ scrollBehavior: 'smooth' }}
    >
      {/* Dot-grid background — fixed so it doesn't scroll */}
      <div
        className="fixed inset-0 pointer-events-none"
        style={{
          backgroundImage: 'radial-gradient(circle, rgba(15,42,74,0.07) 1px, transparent 1px)',
          backgroundSize: '22px 22px',
        }}
      />

      {/* ── DEMO BANNER (very top, compact) ────────────────────────── */}
      {DEMO_MODE && (
        <div className="relative z-10 flex items-center justify-center gap-2 px-4 py-2 bg-amber-50 border-b border-amber-300 text-amber-800 text-[10px] font-extrabold uppercase tracking-widest">
          <FlaskConical className="h-3.5 w-3.5 shrink-0" />
          Demo Environment — Sample data only. Not for operational use.
        </div>
      )}

      {/* ── MAIN CONTENT — centred column ──────────────────────────── */}
      <div className="relative z-10 flex flex-col items-center justify-start px-4 pt-6 pb-8 gap-4 w-full max-w-md mx-auto">

        {/* Emblem */}
        <div className="text-center">
          <div className="inline-flex items-center justify-center p-3 rounded-2xl bg-white border border-gov-border shadow-sm mb-3">
            <ShieldCheck className="h-9 w-9 text-gov-gold" />
          </div>
          <h1 className="text-lg font-bold font-serif tracking-tight text-gov-navy uppercase leading-tight">
            Karnataka State Police
          </h1>
          <p className="text-[10px] font-extrabold text-gov-gold tracking-widest uppercase mt-0.5">
            State Crime Records Bureau (SCRB)
          </p>
          <div className="mt-1.5 inline-block px-3 py-0.5 rounded-full bg-slate-200/60 border border-slate-300/40 text-[9px] text-slate-500 font-bold uppercase tracking-wider">
            🛡️ Restricted Official Access Only
          </div>
        </div>

        {/* ── Login Form ─────────────────────────────────────────────── */}
        <div className="w-full bg-white border border-gov-border rounded-2xl p-6 shadow-md">
          <div className="mb-4 pb-3 border-b border-slate-100">
            <h2 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Officer Authentication</h2>
            <p className="text-[10px] text-slate-400 mt-0.5">Enter your credentials to initiate secure session</p>
          </div>

          {/* Error */}
          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-gov-red">
              <AlertCircle className="h-4 w-4 text-gov-red shrink-0 mt-0.5" />
              <span className="font-semibold">{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Username */}
            <div>
              <label className="block text-[10px] font-extrabold text-slate-500 uppercase tracking-wider mb-1.5">
                User Identification
              </label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none" />
                <input
                  type="text"
                  required
                  placeholder="Enter username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full bg-slate-50 border border-gov-border rounded-xl pl-9 pr-4 py-2.5 text-xs text-slate-800 focus:outline-none focus:border-gov-gold transition-colors font-medium"
                />
              </div>
            </div>

            {/* Password */}
            <div>
              <label className="block text-[10px] font-extrabold text-slate-500 uppercase tracking-wider mb-1.5">
                Secret Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none" />
                <input
                  type="password"
                  required
                  placeholder="••••••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full bg-slate-50 border border-gov-border rounded-xl pl-9 pr-4 py-2.5 text-xs text-slate-800 focus:outline-none focus:border-gov-gold transition-colors font-medium"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-gov-navy hover:bg-gov-navyLight text-white text-xs font-bold uppercase rounded-xl transition-all shadow disabled:opacity-40"
            >
              {loading ? 'Authorizing...' : 'Initiate Verification'}
            </button>
          </form>
        </div>

        {/* ── DEMO ACCESS PANEL ──────────────────────────────────────── */}
        {DEMO_MODE && (
          <div className="w-full bg-amber-50 border-2 border-amber-300 rounded-2xl p-4 shadow-sm">
            {/* Header */}
            <div className="flex items-center gap-2 mb-3">
              <Zap className="h-4 w-4 text-amber-600 shrink-0" />
              <div>
                <p className="text-[10px] font-extrabold text-amber-800 uppercase tracking-widest leading-none">
                  Demo Access — For Judging / Presentation Only
                </p>
                <p className="text-[9px] text-amber-600 mt-0.5">
                  Click a role → fills credentials → click Initiate Verification
                </p>
              </div>
            </div>

            {/* 2×2 grid — all 4 buttons visible without scrolling */}
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acct) => (
                <button
                  key={acct.username}
                  onClick={() => fillDemo(acct)}
                  className={`${acct.color} text-white rounded-xl p-3 text-left transition-all hover:opacity-90 hover:scale-[1.02] active:scale-100 shadow-sm`}
                >
                  <p className="text-[10px] font-extrabold uppercase tracking-wide leading-none">
                    {acct.label}
                  </p>
                  <p className="text-[9px] opacity-80 mt-1 font-mono">{acct.username}</p>
                  <p className="text-[8px] opacity-60 mt-0.5">{acct.desc}</p>
                </button>
              ))}
            </div>

            <p className="text-[9px] text-amber-600 text-center mt-3 font-bold">
              Password for all accounts:{' '}
              <span className="font-mono bg-amber-100 px-1 rounded">KspPassword123!</span>
            </p>
          </div>
        )}

        {/* Legal notice */}
        <p className="text-center text-[9px] text-slate-400 leading-relaxed max-w-xs">
          WARNING: Unauthorized access is prohibited under the Information Technology Act.
          All sessions are logged.
        </p>
      </div>
    </div>
  );
}
