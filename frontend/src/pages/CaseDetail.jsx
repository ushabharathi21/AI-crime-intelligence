import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  ArrowLeft, ShieldCheck, ShieldAlert, FileText, 
  User, Shield, MapPin, Calendar, Clock, Lock, Award
} from 'lucide-react';
import { useAuth } from '../App';

export default function CaseDetail() {
  const { firId } = useParams();
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [fir, setFir] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchFirDetail = async () => {
      setLoading(true);
      setError('');
      try {
        const res = await axios.get(`/fir/${firId}`, {
          headers: { Authorization: `Bearer ${accessToken}` }
        });
        setFir(res.data);
      } catch (err) {
        console.error(err);
        if (err.response && err.response.status === 403) {
          setError(err.response.data.detail || 'Access Denied: Jurisdictional boundary violation.');
        } else {
          setError('Failed to load FIR case details.');
        }
      } finally {
        setLoading(false);
      }
    };
    if (accessToken && firId) {
      fetchFirDetail();
    }
  }, [accessToken, firId]);

  const formatDateTime = (dtStr) => {
    try {
      const date = new Date(dtStr);
      return date.toLocaleString('en-IN', {
        day: '2-digit', month: 'short', year: 'numeric',
        hour: '2-digit', minute: '2-digit', hour12: true
      });
    } catch (e) {
      return dtStr;
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="max-w-4xl mx-auto space-y-6">

        {/* ── Back button header ─────────────────────────────────── */}
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate(-1)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-gov-border hover:bg-slate-50 text-xs font-bold text-slate-600 transition-all shadow-sm"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back
          </button>
          {fir && (
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
              Case File — {fir.fir_no}
            </span>
          )}
        </div>

        {/* ── Error boundary ─────────────────────────────────────── */}
        {error ? (
          <div className="p-8 bg-white border border-red-200 rounded-3xl text-center space-y-4 shadow-sm">
            <div className="h-14 w-14 rounded-full bg-red-50 border border-red-200 text-gov-red flex items-center justify-center mx-auto">
              <Lock className="h-7 w-7" />
            </div>
            <h3 className="text-base font-bold text-gov-navy font-serif uppercase tracking-wider">
              {error.includes('403') || error.includes('denied') || error.includes('Access')
                ? 'Jurisdiction Boundary'
                : error.includes('404') || error.includes('not found')
                ? 'Case File Not Found'
                : 'Failed to Load Case File'}
            </h3>
            <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed">{error}</p>
            <div className="flex gap-3 justify-center">
              <button
                onClick={() => navigate(-1)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 border border-gov-border text-xs font-bold rounded-xl transition-all text-slate-700"
              >
                ← Go Back
              </button>
              <button
                onClick={() => navigate('/cases')}
                className="px-4 py-2 bg-gov-navy hover:bg-gov-navyLight text-white text-xs font-bold rounded-xl transition-all"
              >
                Case Files DB
              </button>
            </div>
          </div>
        ) : loading ? (
          <div className="py-24 text-center text-slate-500 text-xs flex flex-col items-center justify-center gap-3">
            <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
            <span>Retrieving case file from database...</span>
          </div>
        ) : !fir ? (
          <div className="py-24 text-center text-slate-400 text-xs">No case data returned.</div>
        ) : (
          <div className="space-y-6">
            
            {/* Core Incident Card */}
            <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm grid grid-cols-1 md:grid-cols-2 gap-6 relative overflow-hidden">
              <div className="absolute top-0 left-0 w-2 h-full bg-gov-navy"></div>

              <div className="space-y-4">
                <div className="pb-3 border-b border-slate-100">
                  <span className="text-[9px] font-extrabold text-slate-400 uppercase tracking-widest">FIR Number</span>
                  <h2 className="text-xl font-bold text-gov-navy font-mono mt-0.5">{fir.fir_no}</h2>
                </div>

                <div className="grid grid-cols-2 gap-4 text-xs">
                  <div>
                    <span className="text-slate-500 block mb-0.5">Crime Category</span>
                    <span className="inline-block px-2.5 py-0.5 rounded bg-slate-50 border border-gov-border text-[10px] font-bold text-slate-650">
                      {fir.crime_type}
                    </span>
                  </div>

                  <div>
                    <span className="text-slate-500 block mb-0.5">District Scope</span>
                    <span className="text-gov-navy font-bold">{fir.district}</span>
                  </div>

                  <div>
                    <span className="text-slate-500 block mb-0.5">Police Station</span>
                    <span className="text-gov-navy font-bold">{fir.station}</span>
                  </div>

                  <div>
                    <span className="text-slate-500 block mb-0.5">IPC Sections</span>
                    <span className="text-slate-600 font-mono font-bold">{fir.ipc_sections}</span>
                  </div>
                </div>
              </div>

              <div className="space-y-4">
                <div className="pb-3 border-b border-slate-100">
                  <span className="text-[9px] font-extrabold text-slate-400 uppercase tracking-widest">Investigation Status</span>
                  <div className="mt-1">
                    <span className={`inline-block px-3 py-1 rounded-full text-[10px] font-extrabold uppercase border ${
                      fir.status === 'Under Investigation' 
                        ? 'bg-amber-50 text-gov-gold border-gov-gold/30' 
                        : 'bg-emerald-50 text-emerald-600 border-emerald-250'
                    }`}>
                      {fir.status}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 text-xs">
                  <div className="flex items-center space-x-2.5">
                    <Calendar className="h-4.5 w-4.5 text-slate-400 shrink-0" />
                    <div>
                      <span className="text-slate-500 block text-[9px] uppercase">Date of Offence</span>
                      <span className="text-slate-700 font-bold font-mono">{formatDateTime(fir.date_of_offence)}</span>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2.5">
                    <Clock className="h-4.5 w-4.5 text-slate-400 shrink-0" />
                    <div>
                      <span className="text-slate-500 block text-[9px] uppercase">Date Reported</span>
                      <span className="text-slate-700 font-bold font-mono">{formatDateTime(fir.date_reported)}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Accused & Case Outcomes */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              
              {/* Suspect / Accused Status */}
              <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm">
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider mb-4 pb-3 border-b border-slate-100 flex items-center space-x-2">
                  <Shield className="h-4.5 w-4.5 text-gov-gold" />
                  <span>Accused / Suspect Status</span>
                </h3>
                
                <div className="space-y-4 text-xs">
                  <div>
                    <span className="text-slate-500 block mb-1">Accused Current Status</span>
                    <span className={`inline-block px-3 py-1 rounded-lg text-[10px] font-extrabold uppercase border ${
                      fir.accused_current_status === 'Absconding' ? 'bg-red-50 text-gov-red border-red-200' :
                      fir.accused_current_status === 'In Judicial Custody' ? 'bg-blue-50 text-blue-600 border-blue-200' :
                      fir.accused_current_status === 'On Bail' ? 'bg-amber-50 text-gov-gold border-gov-gold/30' :
                      'bg-emerald-50 text-emerald-600 border-emerald-250'
                    }`}>
                      {fir.accused_current_status}
                    </span>
                  </div>

                  {fir.punishment_awarded && (
                    <div className="p-3.5 bg-slate-50 border border-gov-border rounded-xl">
                      <div className="flex items-center space-x-1.5 text-[9px] font-bold text-slate-500 uppercase mb-1">
                        <Award className="h-4 w-4 text-emerald-600" />
                        <span>Punishment Awarded</span>
                      </div>
                      <p className="text-[11px] text-emerald-700 leading-relaxed font-bold">
                        {fir.punishment_awarded}
                      </p>
                    </div>
                  )}
                </div>
              </div>

              {/* Victim Details */}
              <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm">
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider mb-4 pb-3 border-b border-slate-100 flex items-center space-x-2">
                  <User className="h-4.5 w-4.5 text-gov-navy" />
                  <span>Victim Information</span>
                </h3>

                {fir.victims && fir.victims.length > 0 ? (
                  <div className="space-y-4">
                    {fir.victims.map((v) => (
                      <div key={v.id} className="text-xs space-y-3">
                        <div>
                          <span className="text-slate-500 block mb-0.5">Victim Name</span>
                          <span className="text-slate-800 font-bold">{v.name}</span>
                        </div>
                        <div>
                          <span className="text-slate-500 block mb-0.5">Contact Number (Masked)</span>
                          <span className="text-slate-700 font-mono font-semibold">{v.contact_masked}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">No victim details registered for this incident.</p>
                )}
              </div>
            </div>

            {/* Brief Facts of Case */}
            <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm">
              <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider mb-3 pb-3 border-b border-slate-100 flex items-center space-x-2">
                <FileText className="h-4.5 w-4.5 text-gov-navy" />
                <span>Brief Facts & Crime Summary</span>
              </h3>
              <p className="text-xs text-slate-700 leading-relaxed font-sans pr-2 whitespace-pre-line">
                {fir.brief_facts}
              </p>
            </div>

            {/* Investigating Officer */}
            {fir.investigating_officer && (
              <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm">
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider mb-4 pb-3 border-b border-slate-100 flex items-center space-x-2">
                  <ShieldCheck className="h-4.5 w-4.5 text-gov-navy" />
                  <span>Investigating Officer Profile</span>
                </h3>
                
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="flex items-start space-x-2.5">
                    <User className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                    <div>
                      <span className="text-slate-500 block text-[9px] uppercase">Officer Name</span>
                      <span className="text-slate-800 font-bold">{fir.investigating_officer.name}</span>
                    </div>
                  </div>

                  <div className="flex items-start space-x-2.5">
                    <FileText className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                    <div>
                      <span className="text-slate-500 block text-[9px] uppercase">Badge Number</span>
                      <span className="text-slate-800 font-bold font-mono">{fir.investigating_officer.badge_no}</span>
                    </div>
                  </div>

                  <div className="flex items-start space-x-2.5">
                    <MapPin className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                    <div>
                      <span className="text-slate-500 block text-[9px] uppercase">Assigned Command</span>
                      <span className="text-slate-800 font-semibold">{fir.investigating_officer.rank} • {fir.investigating_officer.station}</span>
                    </div>
                  </div>
                </div>
              </div>
            )}

          </div>
        )}
      </div>
    </div>
  );
}
