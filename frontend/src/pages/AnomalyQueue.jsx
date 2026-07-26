import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  RefreshCw, AlertCircle, 
  FileText, AlertTriangle 
} from 'lucide-react';
import { useAuth } from '../App';

export default function AnomalyQueue() {
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [anomalies, setAnomalies] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchAnomalies = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await axios.get('/predictive/anomaly-queue', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setAnomalies(res.data);
    } catch (err) {
      console.error(err);
      setError('Failed to query anomaly queue database.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnomalies();
  }, [accessToken]);

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="max-w-5xl mx-auto space-y-6">
        
        {/* Title Block */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Anomaly & Risk Audits</h2>
            <p className="text-[10px] text-slate-500 font-bold uppercase mt-0.5">IsolationForest statistical outliers</p>
          </div>
          <button
            onClick={fetchAnomalies}
            disabled={loading}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-white border border-gov-border hover:bg-slate-50 text-[10px] font-bold text-slate-650 transition-colors disabled:opacity-40"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
            <span>Sync Queue</span>
          </button>
        </div>

        {error && (
          <div className="flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
            <AlertCircle className="h-5 w-5" />
            <span>{error}</span>
          </div>
        )}

        {/* Ethical policing context reminder */}
        <div className="bg-amber-50/50 border border-gov-gold/30 p-5 rounded-3xl flex items-start space-x-3 text-xs">
          <AlertTriangle className="h-5 w-5 text-gov-gold shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h4 className="font-extrabold text-gov-navy uppercase tracking-wider text-[10px]">Precision Policing Governance Advisory</h4>
            <p className="text-slate-600 leading-relaxed font-medium">
              Cases inside this queue represent statistical outliers (incidents deviating significantly in terms of crime hour, category, and facts length relative to other crimes in that precinct). Flagging is purely indicative and assists supervisors in case file audits.
            </p>
          </div>
        </div>

        {loading ? (
          <div className="py-24 text-center text-slate-500 text-xs flex flex-col items-center justify-center gap-3">
            <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
            <span>Running IsolationForest calculations...</span>
          </div>
        ) : anomalies.length === 0 ? (
          <div className="py-24 text-center text-slate-550 text-xs flex flex-col items-center justify-center gap-3">
            <FileText className="h-10 w-10 text-slate-350" />
            <span>No anomalies detected in current case database.</span>
          </div>
        ) : (
          <div className="bg-white border border-gov-border rounded-3xl overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-gov-border bg-slate-50 text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                    <th className="py-4 px-5">FIR Number</th>
                    <th className="py-4 px-4">Precinct Scope</th>
                    <th className="py-4 px-4">Crime Category</th>
                    <th className="py-4 px-4">Date Reported</th>
                    <th className="py-4 px-4">Deviation Description / Flag Reason</th>
                    <th className="py-4 px-4 text-center">Severity</th>
                    <th className="py-4 px-5 text-right">Dossier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {anomalies.map((fir) => (
                    <tr 
                      key={fir.id}
                      onClick={() => navigate(`/fir/${fir.id}`)}
                      className="hover:bg-slate-50/70 transition-colors cursor-pointer group"
                    >
                      <td className="py-4 px-5 text-gov-navy font-bold font-mono group-hover:text-gov-gold transition-colors">{fir.fir_no}</td>
                      <td className="py-4 px-4 text-slate-700">
                        <p className="font-bold">{fir.station}</p>
                        <span className="text-[9px] text-slate-400 uppercase font-semibold">{fir.district}</span>
                      </td>
                      <td className="py-4 px-4">
                        <span className="inline-block px-2.5 py-0.5 rounded bg-slate-50 border border-gov-border text-[10px] font-bold text-slate-600">
                          {fir.crime_type}
                        </span>
                      </td>
                      <td className="py-4 px-4 text-slate-500 font-mono">{fir.date_reported}</td>
                      <td className="py-4 px-4 text-gov-red font-semibold leading-relaxed max-w-[285px] truncate" title={fir.anomaly_reason}>
                        {fir.anomaly_reason}
                      </td>
                      <td className="py-4 px-4 text-center">
                        <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-mono font-extrabold uppercase border ${
                          fir.severity_score >= 70 ? 'bg-red-50 text-gov-red border-red-200' : 'bg-amber-50 text-gov-gold border-gov-gold/30'
                        }`}>
                          {fir.severity_score}%
                        </span>
                      </td>
                      <td className="py-4 px-5 text-right" onClick={(e) => e.stopPropagation()}>
                        <Link
                          to={`/fir/${fir.id}`}
                          className="inline-block px-3 py-1.5 bg-gov-navy hover:bg-gov-navyLight text-white rounded-lg text-[10px] font-bold transition-colors"
                        >
                          Open Dossier
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
