import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  RefreshCw, AlertCircle, Users, 
  MapPin, Shield, Layers, ArrowRight 
} from 'lucide-react';
import { useAuth } from '../App';

export default function Syndicates() {
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [syndicates, setSyndicates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchSyndicates = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await axios.get('/network/syndicates', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setSyndicates(res.data);
    } catch (err) {
      console.error(err);
      setError('Failed to fetch syndicate structures from database.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSyndicates();
  }, [accessToken]);

  return (
    <div className="flex-1 overflow-auto p-6">
      <div className="max-w-5xl mx-auto space-y-6">
        
        {/* Header title block */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Syndicate Directories</h2>
            <p className="text-[10px] text-slate-500 font-bold uppercase mt-0.5">Louvain Community Group Detection</p>
          </div>
          <button
            onClick={fetchSyndicates}
            disabled={loading}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-white border border-gov-border hover:bg-slate-50 text-[10px] font-bold text-slate-650 transition-colors disabled:opacity-40"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
            <span>Sync Graph</span>
          </button>
        </div>

        {error && (
          <div className="flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
            <AlertCircle className="h-5 w-5" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="py-24 text-center text-slate-550 text-xs flex flex-col items-center justify-center gap-3">
            <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
            <span>Evaluating syndicate networks...</span>
          </div>
        ) : syndicates.length === 0 ? (
          <div className="py-24 text-center text-slate-500 text-xs flex flex-col items-center justify-center gap-3">
            <Users className="h-10 w-10 text-slate-350" />
            <span>No communities detected in database.</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {syndicates.map((syn) => (
              <div
                key={syn.id}
                onClick={() => navigate(`/dashboard/syndicate/${syn.id}`)}
                className="bg-white p-6 rounded-3xl border border-gov-border hover:border-gov-gold/30 cursor-pointer shadow-sm hover:shadow-md transition-all duration-150 flex flex-col justify-between group relative overflow-hidden text-left"
              >
                <div className="absolute top-0 right-0 w-2 h-full bg-slate-100 group-hover:bg-gov-gold transition-colors"></div>

                <div className="space-y-4">
                  <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                    <h3 className="text-sm font-bold text-gov-navy group-hover:text-gov-gold transition-colors uppercase truncate max-w-[200px]">
                      {syn.name}
                    </h3>
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-lg bg-slate-50 border border-gov-border text-[9px] font-extrabold text-slate-650">
                      {syn.member_count} Members
                    </span>
                  </div>

                  <div className="space-y-3.5 text-xs text-slate-650">
                    <div className="flex items-start space-x-2.5">
                      <MapPin className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="text-slate-400 block text-[9px] uppercase tracking-wider font-bold">Districts Spanned</span>
                        <span className="text-slate-700 font-bold">{syn.districts.join(', ')}</span>
                      </div>
                    </div>

                    <div className="flex items-start space-x-2.5">
                      <Shield className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="text-slate-400 block text-[9px] uppercase tracking-wider font-bold">Key Ringleader</span>
                        <span className="text-slate-700 font-bold">{syn.ringleader_name}</span>
                      </div>
                    </div>

                    <div className="flex items-start space-x-2.5">
                      <Layers className="h-4.5 w-4.5 text-slate-400 shrink-0 mt-0.5" />
                      <div>
                        <span className="text-slate-400 block text-[9px] uppercase tracking-wider font-bold">Common Modus Operandi</span>
                        <p className="text-[11px] text-slate-600 mt-0.5 line-clamp-2 leading-relaxed">
                          {syn.common_mo}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="mt-6 pt-3 border-t border-slate-100 flex items-center justify-between text-[9px] font-bold text-gov-navy uppercase tracking-wider group-hover:text-gov-gold">
                  <span>Inspect Syndicate Dossier</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
