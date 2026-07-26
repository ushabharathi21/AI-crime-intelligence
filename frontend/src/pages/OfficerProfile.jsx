import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  Award, Shield, FileText, User, 
  MapPin, ShieldAlert, CheckCircle, Clock 
} from 'lucide-react';
import { useAuth } from '../App';

export default function OfficerProfile() {
  const { id } = useParams();
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchOfficerProfile = async () => {
      setLoading(true);
      setError('');
      try {
        const res = await axios.get(`/officers/${id}`, {
          headers: { Authorization: `Bearer ${accessToken}` }
        });
        setProfile(res.data);
      } catch (err) {
        console.error(err);
        if (err.response && err.response.status === 403) {
          setError(err.response.data.detail || 'Access Denied: Jurisdictional boundary violation.');
        } else {
          setError('Failed to retrieve officer profile.');
        }
      } finally {
        setLoading(false);
      }
    };
    if (accessToken && id) {
      fetchOfficerProfile();
    }
  }, [accessToken, id]);

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="max-w-5xl mx-auto">
        
        {error ? (
          <div className="p-8 bg-white border border-red-200 rounded-3xl text-center space-y-4 shadow-sm">
            <div className="h-14 w-14 rounded-full bg-red-50 border border-red-200 text-gov-red flex items-center justify-center mx-auto">
              <ShieldAlert className="h-7 w-7" />
            </div>
            <h3 className="text-base font-bold text-gov-navy font-serif uppercase tracking-wider">Access Restrained</h3>
            <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed">
              {error} You can only inspect officers located inside your assigned district command.
            </p>
            <button
              onClick={() => navigate(-1)}
              className="px-4 py-2 bg-slate-100 hover:bg-slate-200 border border-gov-border text-xs font-bold rounded-xl transition-all text-slate-700"
            >
              Go Back
            </button>
          </div>
        ) : loading ? (
          <div className="py-24 text-center text-slate-500 text-xs flex flex-col items-center justify-center gap-3">
            <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
            <span>Loading personnel files...</span>
          </div>
        ) : (
          <div className="space-y-6">
            
            {/* Profile Card & Criticality Score Breakdown */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              
              {/* 1. Core Profile Details Card */}
              <div className="md:col-span-2 bg-white border border-gov-border rounded-3xl p-6 shadow-sm relative overflow-hidden flex flex-col justify-between">
                <div className="absolute top-0 left-0 w-2 h-full bg-gov-navy"></div>

                <div className="space-y-4 text-xs">
                  <div className="pb-3 border-b border-slate-100">
                    <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest">Badge Number</span>
                    <h2 className="text-xl font-bold text-gov-navy font-mono mt-0.5">{profile.officer.badge_no}</h2>
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <span className="text-slate-500 block mb-0.5">Rank / Designation</span>
                      <span className="text-slate-800 font-bold">{profile.officer.rank}</span>
                    </div>

                    <div>
                      <span className="text-slate-500 block mb-0.5">District Command</span>
                      <span className="text-slate-800 font-bold">{profile.officer.district}</span>
                    </div>

                    <div>
                      <span className="text-slate-500 block mb-0.5">Police Station Precinct</span>
                      <span className="text-slate-800 font-bold">{profile.officer.station}</span>
                    </div>

                    <div>
                      <span className="text-slate-500 block mb-0.5">Active Cases Assigned</span>
                      <span className="text-slate-800 font-bold font-mono">{profile.officer.cases_active}</span>
                    </div>
                  </div>
                </div>
                
                <div className="pt-4 mt-4 border-t border-slate-100 flex items-center space-x-2">
                  <User className="h-4.5 w-4.5 text-slate-400" />
                  <span className="text-[10px] text-slate-400 font-medium">Verified service credentials</span>
                </div>
              </div>

              {/* 2. Criticality scorecard */}
              <div className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm flex flex-col justify-between">
                <div className="pb-3 border-b border-slate-100">
                  <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest">Criticality Score</span>
                  <div className="flex items-baseline space-x-2 mt-1">
                    <span className="text-3xl font-bold text-gov-red font-mono">
                      {profile.criticality_metrics.criticality_score}%
                    </span>
                    <span className="text-[9px] text-slate-400 font-semibold uppercase tracking-wide">Precinct Load</span>
                  </div>
                </div>

                <div className="space-y-3.5 text-[11px] py-3 text-slate-650 font-bold">
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500 font-medium font-sans">Organized Crime Cases</span>
                    <span className="text-gov-navy font-mono">{profile.criticality_metrics.organized_crime_cases}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500 font-medium font-sans">Average Complexity</span>
                    <span className="text-gov-navy font-mono">{profile.criticality_metrics.average_complexity}/10</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-slate-500 font-medium font-sans">Resolution Rate</span>
                    <span className="text-gov-navy font-mono">{profile.criticality_metrics.resolution_rate}%</span>
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 text-[9px] text-slate-450 leading-relaxed font-sans font-medium">
                  Computed as: (Org Cases * 15) + (Avg Complexity * 5) + (Resolution Rate * 30).
                </div>
              </div>
            </div>

            {/* Active Caseload table */}
            <div className="bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col">
              <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center space-x-2">
                <Clock className="h-4.5 w-4.5 text-gov-navy" />
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Active Caseload</h3>
              </div>

              <div className="p-5">
                {profile.active_cases.length === 0 ? (
                  <p className="text-xs text-slate-450 text-center py-6">No active investigations assigned.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-gov-border text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                          <th className="pb-3 pr-4">FIR Number</th>
                          <th className="pb-3 px-4">Crime Category</th>
                          <th className="pb-3 px-4">Precinct</th>
                          <th className="pb-3 px-4">Date Reported</th>
                          <th className="pb-3 pl-4 text-right">Inspect dossier</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {profile.active_cases.map((fir) => (
                          <tr 
                            key={fir.id}
                            onClick={() => navigate(`/fir/${fir.id}`)}
                            className="hover:bg-slate-50/70 cursor-pointer transition-colors"
                          >
                            <td className="py-3 pr-4 text-gov-navy font-bold font-mono">{fir.fir_no}</td>
                            <td className="py-3 px-4 text-slate-700 font-semibold">{fir.crime_type}</td>
                            <td className="py-3 px-4 text-slate-500">{fir.station}</td>
                            <td className="py-3 px-4 text-slate-400 font-mono">{fir.date_reported}</td>
                            <td className="py-3 pl-4 text-right" onClick={(e) => e.stopPropagation()}>
                              <button 
                                onClick={() => navigate(`/fir/${fir.id}`)}
                                className="inline-block px-2.5 py-1 bg-gov-navy hover:bg-gov-navyLight text-white rounded-lg text-[10px] font-bold transition-colors"
                              >
                                Open FIR
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>

            {/* Resolved cases timelines */}
            <div className="bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col">
              <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center space-x-2">
                <CheckCircle className="h-4.5 w-4.5 text-emerald-600" />
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Resolved Case Timeline</h3>
              </div>

              <div className="p-5">
                {profile.resolved_cases.length === 0 ? (
                  <p className="text-xs text-slate-400 text-center py-6">No historically resolved cases found.</p>
                ) : (
                  <div className="relative border-l border-slate-200 ml-3 pl-5 py-2 space-y-4">
                    {profile.resolved_cases.map((fir) => (
                      <div 
                        key={fir.id}
                        onClick={() => navigate(`/fir/${fir.id}`)}
                        className="relative group cursor-pointer"
                      >
                        <div className="absolute -left-[26px] top-1.5 h-3.5 w-3.5 rounded-full bg-white border-2 border-emerald-500 group-hover:border-gov-navy transition-colors z-10 flex items-center justify-center">
                          <div className="h-1.5 w-1.5 rounded-full bg-emerald-500 group-hover:bg-gov-navy"></div>
                        </div>

                        <div className="p-3 bg-slate-50 hover:bg-slate-100 border border-gov-border rounded-xl transition-all flex flex-col sm:flex-row sm:items-center justify-between text-xs gap-3">
                          <div>
                            <div className="flex items-center space-x-2">
                              <span className="font-bold text-gov-navy font-mono group-hover:text-gov-gold transition-colors">{fir.fir_no}</span>
                              <span className="px-2 py-0.5 rounded bg-white border border-gov-border text-[9px] font-bold text-slate-500">{fir.crime_type}</span>
                            </div>
                            <p className="text-[10px] text-slate-500 mt-1 capitalize">{fir.station}</p>
                          </div>

                          <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0">
                            <span className="font-mono text-slate-400 font-semibold">{fir.date_resolved}</span>
                            <span className="inline-block px-2.5 py-0.5 rounded text-[8px] font-extrabold uppercase border bg-emerald-50 text-emerald-600 border-emerald-200">
                              {fir.status}
                            </span>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

          </div>
        )}
      </div>
    </div>
  );
}
