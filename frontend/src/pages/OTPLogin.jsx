import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import axios from 'axios';
import { Mail, Phone, Lock, RefreshCw, AlertCircle, ShieldCheck, Zap } from 'lucide-react';
import { useAuth } from '../App';

const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true';

export default function OTPLogin() {
  const { pendingSession, setPendingSession, loginWithToken } = useAuth();
  const navigate = useNavigate();

  if (!pendingSession) {
    return <Navigate to="/login" replace />;
  }

  const [channel, setChannel] = useState(null); // 'phone' | 'email' | null
  const [otp, setOtp] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [cooldown, setCooldown] = useState(0); 
  const [failedAttempts, setFailedAttempts] = useState(0);
  const [locked, setLocked] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const timerRef = useRef(null);

  useEffect(() => {
    if (cooldown > 0) {
      timerRef.current = setInterval(() => {
        setCooldown((prev) => prev - 1);
      }, 1000);
    } else {
      clearInterval(timerRef.current);
    }
    return () => clearInterval(timerRef.current);
  }, [cooldown]);

  const sendOTP = async (selectedChannel) => {
    setError('');
    setInfo('');
    setLoading(true);

    try {
      await axios.post('/auth/otp/send', {
        pending_session_token: pendingSession.token,
        channel: selectedChannel
      });
      
      setChannel(selectedChannel);
      setCooldown(60); 
      setInfo(`A security verification code has been dispatched to your registered ${selectedChannel}.`);
    } catch (err) {
      if (err.response && err.response.data && err.response.data.detail) {
        setError(err.response.data.detail);
      } else {
        setError('Failed to dispatch secure OTP verification token.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleDemoPeek = async () => {
    if (!pendingSession?.token) return;
    setDemoLoading(true);
    setError('');
    try {
      const res = await axios.get(
        `/auth/otp/demo-peek?pending_session_token=${encodeURIComponent(pendingSession.token)}`
      );
      setOtp(String(res.data.demo_otp));
      setInfo(`Demo OTP auto-filled: ${res.data.demo_otp} (expires ${new Date(res.data.expires_at).toLocaleTimeString('en-IN')})`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not fetch demo OTP.');
    } finally {
      setDemoLoading(false);
    }
  };

  const handleVerify = async (e) => {
    e.preventDefault();
    if (otp.length !== 6 || locked || loading) return;

    setError('');
    setInfo('');
    setLoading(true);

    try {
      const res = await axios.post('/auth/otp/verify', {
        pending_session_token: pendingSession.token,
        otp: otp
      });
      
      loginWithToken(res.data.access_token);
      navigate('/dashboard');
    } catch (err) {
      const attempts = failedAttempts + 1;
      setFailedAttempts(attempts);
      
      if (attempts >= 3) {
        setLocked(true);
        setError('Maximum verification attempts exceeded. Your login request is blocked. Please restart verification.');
        setTimeout(() => {
          setPendingSession(null);
          navigate('/login');
        }, 5000);
      } else {
        if (err.response && err.response.data && err.response.data.detail) {
          setError(err.response.data.detail);
        } else {
          setError(`Invalid security code entered. Attempt ${attempts} of 3.`);
        }
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-gov-bg p-4 font-sans select-none">
      
      <div 
        className="absolute inset-0 opacity-5 pointer-events-none"
        style={{
          backgroundImage: `radial-gradient(circle, rgba(15,42,74,0.15) 1px, transparent 1px)`,
          backgroundSize: '24px 24px'
        }}
      ></div>

      <div className="w-full max-w-md z-10 space-y-6">
        
        {/* Emblem header */}
        <div className="mb-6 text-center">
          <div className="inline-flex items-center justify-center p-3 rounded-2xl bg-white border border-gov-border shadow-sm mb-4">
            <ShieldCheck className="h-10 w-10 text-gov-gold" />
          </div>
          <h1 className="text-xl font-bold font-serif tracking-tight text-gov-navy uppercase">
            KARNATAKA STATE POLICE
          </h1>
          <p className="text-[10px] font-extrabold text-gov-gold tracking-widest uppercase mt-0.5">
            State Crime Records Bureau (SCRB)
          </p>
        </div>

        {/* Form panel wrapper */}
        <div className="bg-white border border-gov-border rounded-3xl p-8 shadow-md">
          
          {locked ? (
            <div className="text-center py-6 space-y-3">
              <div className="h-14 w-14 rounded-full bg-red-50 border border-red-200 text-gov-red flex items-center justify-center mx-auto animate-pulse">
                <AlertCircle className="h-7 w-7" />
              </div>
              <h3 className="text-sm font-bold text-gov-navy uppercase">Access Blocked</h3>
              <p className="text-xs text-slate-500 leading-relaxed">
                Maximum verification attempts exceeded. Returning to credentials authentication portal...
              </p>
            </div>
          ) : (
            <>
              {error && (
                <div className="mb-5 flex items-start space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
                  <AlertCircle className="h-4.5 w-4.5 shrink-0 text-gov-red mt-0.5" />
                  <span className="font-semibold">{error}</span>
                </div>
              )}

              {info && (
                <div className="mb-5 flex items-start space-x-2 rounded-xl bg-emerald-50 border border-emerald-250 p-4 text-xs text-emerald-700">
                  <ShieldCheck className="h-4.5 w-4.5 shrink-0 text-emerald-600 mt-0.5" />
                  <span className="font-semibold">{info}</span>
                </div>
              )}

              {!channel ? (
                <div className="space-y-6">
                  <div className="pb-3 border-b border-slate-100">
                    <h3 className="text-sm font-bold text-gov-navy uppercase tracking-wider">MFA Channel</h3>
                    <p className="text-xs text-slate-400 mt-1">Select a verified communication channel below</p>
                  </div>

                  <div className="space-y-3">
                    <button
                      onClick={() => sendOTP('phone')}
                      disabled={loading}
                      className="w-full flex items-center justify-between p-4 bg-slate-50 hover:bg-slate-100 border border-gov-border rounded-2xl transition-all duration-150 text-left"
                    >
                      <div className="flex items-center space-x-3.5">
                        <div className="p-2.5 rounded-xl bg-slate-200/50 text-gov-navy border border-gov-border">
                          <Phone className="h-5 w-5" />
                        </div>
                        <div>
                          <p className="text-xs font-bold text-gov-navy uppercase tracking-wider">SMS / Phone</p>
                          <p className="text-[11px] text-slate-500 font-mono mt-0.5">{pendingSession.phone}</p>
                        </div>
                      </div>
                      <span className="text-[10px] font-bold text-gov-gold uppercase tracking-widest bg-amber-50 px-2.5 py-1 rounded-md border border-gov-gold/30">Send</span>
                    </button>

                    <button
                      onClick={() => sendOTP('email')}
                      disabled={loading}
                      className="w-full flex items-center justify-between p-4 bg-slate-50 hover:bg-slate-100 border border-gov-border rounded-2xl transition-all duration-150 text-left"
                    >
                      <div className="flex items-center space-x-3.5">
                        <div className="p-2.5 rounded-xl bg-slate-200/50 text-gov-navy border border-gov-border">
                          <Mail className="h-5 w-5" />
                        </div>
                        <div>
                          <p className="text-xs font-bold text-gov-navy uppercase tracking-wider">Official Email</p>
                          <p className="text-[11px] text-slate-500 font-mono mt-0.5">{pendingSession.email}</p>
                        </div>
                      </div>
                      <span className="text-[10px] font-bold text-gov-gold uppercase tracking-widest bg-amber-50 px-2.5 py-1 rounded-md border border-gov-gold/30">Send</span>
                    </button>
                  </div>
                </div>
              ) : (
                <form onSubmit={handleVerify} className="space-y-6">
                  <div className="pb-3 border-b border-slate-100">
                    <h3 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Enter Verification Code</h3>
                    <p className="text-xs text-slate-400 mt-1">
                      A code has been dispatched to your <span className="text-gov-gold font-bold capitalize">{channel}</span>
                    </p>
                  </div>

                  <div>
                    <div className="relative">
                      <div className="absolute inset-y-0 left-0 flex items-center pl-3.5 pointer-events-none">
                        <Lock className="h-4.5 w-4.5 text-slate-400" />
                      </div>
                      <input
                        type="text"
                        required
                        maxLength={6}
                        pattern="[0-9]*"
                        inputMode="numeric"
                        placeholder="Enter 6-Digit OTP"
                        value={otp}
                        onChange={(e) => setOtp(e.target.value.replace(/[^0-9]/g, ''))}
                        className="block w-full pl-10 pr-4 py-3 bg-slate-50 border border-gov-border rounded-xl text-slate-800 placeholder-slate-400 focus:outline-none focus:border-gov-gold text-center text-xl font-bold letter-spacing-custom transition-all"
                      />
                    </div>
                    
                    <div className="flex justify-between items-center mt-3 px-1 text-[10px]">
                      <span className="text-slate-500 font-bold uppercase">
                        Failed attempts: <span className="text-gov-red">{failedAttempts}/3</span>
                      </span>
                      {cooldown > 0 ? (
                        <span className="text-slate-450 font-bold">
                          Resend Code in {cooldown}s
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => sendOTP(channel)}
                          className="inline-flex items-center space-x-1 text-gov-gold hover:text-gov-goldLight font-bold uppercase tracking-wider transition-colors"
                        >
                          <RefreshCw className="h-3 w-3" />
                          <span>Resend OTP</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Demo OTP auto-fill — only visible in DEMO_MODE */}
                  {DEMO_MODE && channel && (
                    <button
                      type="button"
                      onClick={handleDemoPeek}
                      disabled={demoLoading}
                      className="w-full flex items-center justify-center space-x-2 py-2 bg-amber-50 border-2 border-amber-300 hover:bg-amber-100 text-amber-800 text-[10px] font-extrabold uppercase rounded-xl transition-all disabled:opacity-40"
                    >
                      <Zap className="h-3.5 w-3.5 shrink-0" />
                      <span>{demoLoading ? 'Fetching OTP...' : '⚡ Auto-fill Demo OTP (Judging Mode)'}</span>
                    </button>
                  )}

                  <button
                    type="submit"
                    disabled={loading || otp.length !== 6}
                    className="w-full py-2.5 bg-gov-navy hover:bg-gov-navyLight text-white text-xs font-bold uppercase rounded-xl transition-all shadow disabled:opacity-40"
                  >
                    {loading ? 'Verifying...' : 'Authorize Access'}
                  </button>

                  <div className="text-center pt-2">
                    <button
                      type="button"
                      onClick={() => setChannel(null)}
                      className="text-[11px] text-slate-400 hover:text-gov-navy font-bold underline transition-colors"
                    >
                      Use alternative channel
                    </button>
                  </div>
                </form>
              )}
            </>
          )}
        </div>

        <div className="text-center text-[10px] text-slate-400 leading-relaxed max-w-sm mx-auto px-4">
          OTP requests expire after 5 minutes.<br />
          Need assistance? Reach the KSP SCRB Helpdesk.
        </div>
      </div>
      
      <style>{`
        .letter-spacing-custom {
          letter-spacing: 0.15em;
        }
      `}</style>
    </div>
  );
}
