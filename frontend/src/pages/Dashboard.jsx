import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  Shield, FileText, User, MapPin, 
  Layers, Clock, RefreshCw, ChevronRight, FileSpreadsheet, ShieldCheck
} from 'lucide-react';
import { useAuth } from '../App';

export default function Dashboard() {
  const { user, accessToken } = useAuth();
  const navigate = useNavigate();

  // Metric Stats
  const [stats, setStats] = useState({ total: 0, active: 0, solved: 0 });
  const [summaryData, setSummaryData] = useState(null);
  const [loadingStats, setLoadingStats] = useState(false);

  // Audit Logs (only for Auditor / Admin)
  const [logs, setLogs] = useState([]);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [logError, setLogError] = useState('');

  const isAuditorOrAdmin = ['STATION_OFFICER', 'SCRB_ADMIN'].includes(user?.role);

  const fetchDashboardStats = async () => {
    setLoadingStats(true);
    try {
      // 1. Get summary (counts of solved vs unsolved by district)
      const res = await axios.get('/dashboard/summary', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setSummaryData(res.data);
      setStats({
        total: res.data.total_cases,
        active: res.data.unsolved_cases,
        solved: res.data.solved_cases
      });
    } catch (err) {
      console.error("Failed to load dashboard statistics", err);
    } finally {
      setLoadingStats(false);
    }
  };

  const fetchAuditLogs = async () => {
    if (!isAuditorOrAdmin) return;
    setLoadingLogs(true);
    setLogError('');
    try {
      const res = await axios.get('/audit/logs', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setLogs(res.data);
    } catch (err) {
      console.error(err);
      setLogError('Could not fetch audit logs registry.');
    } finally {
      setLoadingLogs(false);
    }
  };

  useEffect(() => {
    if (accessToken) {
      fetchDashboardStats();
      fetchAuditLogs();
    }
  }, [accessToken]);

  return (
    <div className="flex-1 overflow-y-auto p-6 space-y-6">
      
      {/* Welcome Banner Card */}
      <section className="bg-white border border-gov-border rounded-3xl p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold font-serif text-gov-navy leading-snug">
            Welcome, {user?.username}
          </h2>
          <p className="text-xs text-slate-500 font-semibold mt-1">
            Role: {user?.role?.replace(/_/g, ' ')} {user?.station ? `• ${user.station}` : ''}
          </p>
        </div>
        <div className="flex items-center space-x-3 text-xs bg-gov-bg border border-gov-border px-4 py-2.5 rounded-xl shrink-0">
          <MapPin className="h-4.5 w-4.5 text-gov-gold shrink-0" />
          <div>
            <span className="text-slate-400 block text-[9px] uppercase tracking-wider font-bold">Jurisdiction Scope</span>
            <span className="font-bold text-gov-navy font-mono">
              {user?.district ? `${user.district} Command` : "State-wide (SCRB)"}
            </span>
          </div>
        </div>
      </section>

      {/* Stats Counter Row */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        {/* Total FIRs Card */}
        <Link 
          to="/cases" 
          className="bg-white border border-gov-border rounded-2xl p-5 hover:border-gov-gold/40 shadow-sm transition-all duration-150 flex flex-col justify-between group"
        >
          <div className="flex items-center justify-between border-b border-gov-border pb-3 mb-3">
            <span className="text-[10px] font-extrabold text-gov-navy uppercase tracking-widest">Total FIRs Filed</span>
            <FileSpreadsheet className="h-5 w-5 text-gov-navy/80" />
          </div>
          <div>
            <span className="text-3xl font-bold text-gov-navy font-mono">{stats.total}</span>
            <span className="text-[9px] text-slate-500 font-bold block mt-2 group-hover:text-gov-gold transition-colors">
              Open Case Registry →
            </span>
          </div>
        </Link>

        {/* Unsolved Cases Card */}
        <Link 
          to="/cases?status=Under%20Investigation" 
          className="bg-white border border-gov-border rounded-2xl p-5 hover:border-gov-gold/40 shadow-sm transition-all duration-150 flex flex-col justify-between group"
        >
          <div className="flex items-center justify-between border-b border-gov-border pb-3 mb-3">
            <span className="text-[10px] font-extrabold text-gov-gold uppercase tracking-widest">Unsolved Cases (Active)</span>
            <Shield className="h-5 w-5 text-gov-gold" />
          </div>
          <div>
            <span className="text-3xl font-bold text-gov-gold font-mono">{stats.active}</span>
            <span className="text-[9px] text-slate-500 font-bold block mt-2 group-hover:text-gov-gold transition-colors">
              Filter Active Investigations →
            </span>
          </div>
        </Link>

        {/* Solved Cases Card */}
        <Link 
          to="/cases?status=Solved" 
          className="bg-white border border-gov-border rounded-2xl p-5 hover:border-gov-gold/40 shadow-sm transition-all duration-150 flex flex-col justify-between group"
        >
          <div className="flex items-center justify-between border-b border-gov-border pb-3 mb-3">
            <span className="text-[10px] font-extrabold text-emerald-600 uppercase tracking-widest">Solved Cases</span>
            <ShieldCheck className="h-5 w-5 text-emerald-600" />
          </div>
          <div>
            <span className="text-3xl font-bold text-emerald-600 font-mono">{stats.solved}</span>
            <span className="text-[9px] text-slate-500 font-bold block mt-2 group-hover:text-gov-gold transition-colors">
              Filter Closed Dossiers →
            </span>
          </div>
        </Link>

      </section>

      {/* Main split dashboard section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left Side: Summary or Audit Logs */}
        <div className="lg:col-span-2 space-y-6 flex flex-col">
          
          {/* If Auditor/Admin: Renders Security Audit Trail logs directly */}
          {isAuditorOrAdmin ? (
            <div className="bg-white border border-gov-border rounded-3xl overflow-hidden shadow-sm flex flex-col">
              <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <Clock className="h-4.5 w-4.5 text-gov-navy" />
                  <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Security Access logs</h3>
                </div>
                <button
                  onClick={fetchAuditLogs}
                  disabled={loadingLogs}
                  className="flex items-center space-x-1.5 px-3 py-1 bg-white border border-gov-border hover:bg-slate-50 text-[9px] font-bold text-slate-600 rounded transition-colors"
                >
                  <RefreshCw className={`h-2.5 w-2.5 ${loadingLogs ? 'animate-spin' : ''}`} />
                  <span>Sync Logs</span>
                </button>
              </div>

              <div className="p-4 overflow-x-auto">
                {logError ? (
                  <p className="text-xs text-gov-red p-2">{logError}</p>
                ) : logs.length === 0 ? (
                  <p className="text-xs text-slate-500 text-center py-6">No audit activities registered.</p>
                ) : (
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-gov-border text-slate-400 font-bold uppercase tracking-wider text-[10px] pb-2">
                        <th className="pb-2">User</th>
                        <th className="pb-2">Action</th>
                        <th className="pb-2">Resource</th>
                        <th className="pb-2 font-mono">Timestamp</th>
                        <th className="pb-2 text-right">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {logs.slice(0, 7).map((log) => (
                        <tr key={log.id} className="hover:bg-slate-50/50">
                          <td className="py-2.5 text-gov-navy font-bold">{log.username}</td>
                          <td className="py-2.5">
                            <span className="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-200 text-[9px] text-slate-600 font-semibold font-mono">
                              {log.action}
                            </span>
                          </td>
                          <td className="py-2.5 text-slate-600 font-mono text-[10px]">{log.resource_accessed}</td>
                          <td className="py-2.5 text-slate-400 font-mono text-[10px]">
                            {new Date(log.timestamp).toLocaleTimeString('en-IN')}
                          </td>
                          <td className="py-2.5 text-right">
                            <span className={`inline-block px-1.5 py-0.5 rounded text-[8px] font-extrabold uppercase ${
                              log.status === 'SUCCESS' ? 'text-emerald-600 bg-emerald-50 border border-emerald-200' : 'text-gov-red bg-red-50 border border-red-200'
                            }`}>
                              {log.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          ) : (
            // If investigator/district officer: render simple active cases list
            <div className="bg-white border border-gov-border rounded-3xl overflow-hidden shadow-sm flex flex-col">
              <div className="px-5 py-4 border-b border-gov-border bg-slate-50">
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Your Active Assigned Cases</h3>
              </div>
              <div className="p-5 flex-1 flex flex-col justify-center items-center text-center text-slate-500 text-xs">
                <FileText className="h-8 w-8 text-slate-350 mb-2" />
                <p className="font-semibold">Manage all active dossiers from the Case Files DB.</p>
                <Link to="/cases?status=Under%20Investigation" className="mt-3 px-4 py-2 bg-gov-navy hover:bg-gov-navyLight text-white text-xs font-bold rounded-xl transition-colors">
                  Open Active Files
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Right Side: District summaries counts */}
        <div className="space-y-6">
          <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm">
            <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider pb-3 border-b border-gov-border mb-4">
              District Outlines Summary
            </h3>
            
            {loadingStats ? (
              <p className="text-xs text-slate-500 text-center py-6">Aggregating summaries...</p>
            ) : summaryData?.district_breakdown ? (
              <div className="space-y-3 text-xs">
                {Object.entries(summaryData.district_breakdown).map(([dist, counts]) => (
                  <div key={dist} className="flex justify-between items-center py-1.5 border-b border-slate-50 last:border-b-0">
                    <span className="font-bold text-slate-700">{dist}</span>
                    <div className="flex space-x-2 text-[10px]">
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-600 font-extrabold border border-emerald-200">
                        {counts.solved} Solved
                      </span>
                      <span className="px-2 py-0.5 rounded bg-amber-50 text-gov-gold font-extrabold border border-gov-gold/30">
                        {counts.unsolved} Unsolved
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400 text-center py-4">No statistical breakdowns compiled.</p>
            )}
          </div>

          {/* Quick Actions Panel */}
          <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm space-y-3">
            <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider pb-3 border-b border-gov-border mb-2">
              Command Quick Links
            </h3>
            <Link 
              to="/dashboard/map" 
              className="w-full flex items-center justify-between p-3 bg-slate-50 hover:bg-slate-100 rounded-xl transition-colors text-xs font-bold text-slate-700 group"
            >
              <span>🗺️ Geospatial Map Console</span>
              <ChevronRight className="h-4 w-4 text-slate-400 group-hover:text-gov-navy transition-colors" />
            </Link>
            <Link 
              to="/dashboard/predictive" 
              className="w-full flex items-center justify-between p-3 bg-slate-50 hover:bg-slate-100 rounded-xl transition-colors text-xs font-bold text-slate-700 group"
            >
              <span>📈 Predictive Risk Overlay</span>
              <ChevronRight className="h-4 w-4 text-slate-400 group-hover:text-gov-navy transition-colors" />
            </Link>
          </div>
        </div>

      </div>
    </div>
  );
}
