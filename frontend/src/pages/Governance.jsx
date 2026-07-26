import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  RefreshCw, AlertCircle, ShieldAlert, 
  Users, Layers, Search, Clock 
} from 'lucide-react';
import { useAuth } from '../App';

export default function Governance() {
  const { user, accessToken } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState('directory');
  
  // Officer directory states
  const [officers, setOfficers] = useState([]);
  const [loadingOfficers, setLoadingOfficers] = useState(false);
  const [officerError, setOfficerError] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  // Audit log states
  const [logs, setLogs] = useState([]);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [logError, setLogError] = useState('');

  const isAuditorOrAdmin = ['STATION_OFFICER', 'SCRB_ADMIN'].includes(user?.role);

  useEffect(() => {
    if (isAuditorOrAdmin) {
      setActiveTab('audit');
    } else {
      setActiveTab('directory');
    }
  }, [user]);

  const fetchOfficers = async () => {
    setLoadingOfficers(true);
    setOfficerError('');
    try {
      const res = await axios.get('/officers', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setOfficers(res.data);
    } catch (err) {
      console.error(err);
      setOfficerError('Failed to fetch officer directory registry.');
    } finally {
      setLoadingOfficers(false);
    }
  };

  const fetchLogs = async () => {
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
      setLogError('Access Denied: Could not load governance audit registers.');
    } finally {
      setLoadingLogs(false);
    }
  };

  useEffect(() => {
    fetchOfficers();
    if (isAuditorOrAdmin) {
      fetchLogs();
    }
  }, [accessToken]);

  const filteredOfficers = officers.filter(off => {
    const term = searchQuery.toLowerCase();
    return (
      off.name.toLowerCase().includes(term) ||
      off.badge_no.toLowerCase().includes(term) ||
      off.station.toLowerCase().includes(term) ||
      off.rank.toLowerCase().includes(term)
    );
  });

  return (
    <div className="flex-1 flex overflow-hidden p-6 flex-col">
      
      {/* Tab Select Header Panel */}
      <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Governance Console</h2>
          <p className="text-[10px] text-slate-500 font-bold uppercase mt-0.5">System Security and Directories</p>
        </div>

        {/* Tab Toggle buttons */}
        <div className="flex bg-slate-100 p-1 border border-gov-border rounded-xl space-x-1 self-start sm:self-center">
          {isAuditorOrAdmin && (
            <button
              onClick={() => setActiveTab('audit')}
              className={`px-4 py-2 rounded-lg text-[10px] font-bold uppercase transition-all ${
                activeTab === 'audit' 
                  ? 'bg-gov-navy text-white shadow' 
                  : 'text-slate-650 hover:bg-slate-200'
              }`}
            >
              Security Audit Trail
            </button>
          )}
          <button
            onClick={() => setActiveTab('directory')}
            className={`px-4 py-2 rounded-lg text-[10px] font-bold uppercase transition-all ${
              activeTab === 'directory' 
                ? 'bg-gov-navy text-white shadow' 
                : 'text-slate-655 hover:bg-slate-200'
            }`}
          >
            Officer Directory
          </button>
        </div>
      </div>

      {/* TAB 1: Audit Log Trails */}
      {activeTab === 'audit' && isAuditorOrAdmin && (
        <main className="flex-1 bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col min-w-0">
          <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Layers className="h-4.5 w-4.5 text-gov-navy" />
              <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Access Registry Log Files</h3>
            </div>

            <button
              onClick={fetchLogs}
              disabled={loadingLogs}
              className="flex items-center space-x-1.5 px-3 py-1 bg-white border border-gov-border hover:bg-slate-50 text-[9px] font-bold text-slate-600 rounded transition-colors"
            >
              <RefreshCw className={`h-2.5 w-2.5 ${loadingLogs ? 'animate-spin' : ''}`} />
              <span>Sync Logs</span>
            </button>
          </div>

          <div className="flex-1 overflow-auto p-5">
            {logError ? (
              <div className="flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
                <ShieldAlert className="h-5 w-5" />
                <span>{logError}</span>
              </div>
            ) : loadingLogs ? (
              <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
                <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
                <span>Fetching audit logs...</span>
              </div>
            ) : (
              <div className="overflow-x-auto h-full">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-gov-border text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                      <th className="pb-3 px-3">Timestamp</th>
                      <th className="pb-3 px-3">Username</th>
                      <th className="pb-3 px-3">Access Action</th>
                      <th className="pb-3 px-3">Resource Accessed</th>
                      <th className="pb-3 px-3">Resource ID</th>
                      <th className="pb-3 px-3 text-right">Audit Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {logs.map((log) => (
                      <tr key={log.id} className="hover:bg-slate-50/50">
                        <td className="py-3.5 px-3 text-slate-400 font-mono">
                          {new Date(log.timestamp).toLocaleString('en-IN', {
                            day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit'
                          })}
                        </td>
                        <td className="py-3.5 px-3 text-gov-navy font-bold">{log.username}</td>
                        <td className="py-3.5 px-3">
                          <span className="px-2 py-0.5 rounded bg-slate-50 border border-gov-border text-[10px] text-slate-650 font-semibold font-mono">
                            {log.action}
                          </span>
                        </td>
                        <td className="py-3.5 px-3 text-slate-700 font-medium font-mono">{log.resource_accessed}</td>
                        <td className="py-3.5 px-3 text-slate-400 font-mono">{log.resource_id || "N/A"}</td>
                        <td className="py-3.5 px-3 text-right">
                          <span className={`inline-block px-2 py-0.5 rounded text-[9px] font-extrabold uppercase border ${
                            log.status === 'SUCCESS' 
                              ? 'bg-emerald-50 text-emerald-600 border-emerald-200' 
                              : 'bg-red-50 text-gov-red border-red-200 animate-pulse'
                          }`}>
                            {log.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </main>
      )}

      {/* TAB 2: Officer Directory */}
      {activeTab === 'directory' && (
        <main className="flex-1 bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col min-w-0">
          <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center space-x-2">
              <Users className="h-4.5 w-4.5 text-gov-navy" />
              <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Officer Directory</h3>
            </div>

            {/* Search bar */}
            <div className="relative w-full sm:w-64">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search badge / officer..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-slate-50 border border-gov-border rounded-xl pl-9 pr-3 py-2 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-gov-gold transition-all"
              />
            </div>
          </div>

          <div className="flex-1 overflow-auto p-5">
            {officerError ? (
              <div className="flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
                <AlertCircle className="h-5 w-5" />
                <span>{officerError}</span>
              </div>
            ) : loadingOfficers ? (
              <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
                <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
                <span>Loading directory database...</span>
              </div>
            ) : filteredOfficers.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
                <Users className="h-10 w-10 text-slate-300" />
                <span>No officers found matching search terms.</span>
              </div>
            ) : (
              <div className="overflow-x-auto h-full">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-gov-border text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                      <th className="pb-3.5 pr-4">Badge Number</th>
                      <th className="pb-3.5 px-4">Officer Name</th>
                      <th className="pb-3.5 px-4">Rank / Designation</th>
                      <th className="pb-3.5 px-4">District</th>
                      <th className="pb-3.5 px-4">Precinct</th>
                      <th className="pb-3.5 px-4 text-center">Active Caseload</th>
                      <th className="pb-3.5 pl-4 text-right font-serif">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredOfficers.map((off) => (
                      <tr 
                        key={off.id}
                        onClick={() => navigate(`/officer/${off.id}`)}
                        className="hover:bg-slate-50/70 transition-colors cursor-pointer"
                      >
                        <td className="py-4 pr-4 text-gov-navy font-bold font-mono">{off.badge_no}</td>
                        <td className="py-4 px-4 text-slate-800 font-bold">{off.name}</td>
                        <td className="py-4 px-4 text-slate-500">{off.rank}</td>
                        <td className="py-4 px-4 text-slate-700">{off.district}</td>
                        <td className="py-4 px-4 text-slate-500">{off.station}</td>
                        <td className="py-4 px-4 text-center">
                          <span className={`inline-block px-2.5 py-0.5 rounded text-[10px] font-mono font-extrabold ${
                            off.active_cases > 0 
                              ? 'bg-amber-50 text-gov-gold border border-gov-gold/30' 
                              : 'bg-slate-50 text-slate-400 border border-gov-border'
                          }`}>
                            {off.active_cases} Cases
                          </span>
                        </td>
                        <td className="py-4 pl-4 text-right" onClick={(e) => e.stopPropagation()}>
                          <button
                            onClick={() => navigate(`/officer/${off.id}`)}
                            className="inline-block px-3 py-1.5 bg-gov-navy hover:bg-gov-navyLight text-white rounded-lg text-[10px] font-bold transition-colors"
                          >
                            Open Profile
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </main>
      )}
    </div>
  );
}
