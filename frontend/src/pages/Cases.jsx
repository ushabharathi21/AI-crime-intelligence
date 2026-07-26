import React, { useEffect, useState } from 'react';
import { Link, useSearchParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  ArrowLeft, Search, Filter, RefreshCw, FileText, 
  MapPin, Shield, Calendar, Clock, AlertCircle
} from 'lucide-react';
import { useAuth } from '../App';

export default function Cases() {
  const { user, accessToken } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  // Filter States
  const [firs, setFirs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  
  const [district, setDistrict] = useState(searchParams.get('district') || '');
  const [crimeType, setCrimeType] = useState(searchParams.get('crime_type') || '');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '');
  const [dateStart, setDateStart] = useState(searchParams.get('date_start')?.split('T')[0] || '');
  const [dateEnd, setDateEnd] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  const filterTitle = searchParams.get('title') || 'Case Files Database';
  const idsParam = searchParams.get('ids') || '';

  // If user is district/station scoped, override/lock the district filter
  const isDistrictScoped = ['DISTRICT_OFFICER', 'INVESTIGATOR', 'STATION_OFFICER'].includes(user?.role);
  const activeDistrict = isDistrictScoped ? user.district : district;
  const activeStation  = user?.role === 'STATION_OFFICER' ? user.station : null;

  const fetchCases = async () => {
    setLoading(true);
    setError('');
    try {
      // Build query params
      const params = new URLSearchParams();
      if (activeDistrict) params.append('district', activeDistrict);
      if (activeStation) params.append('station', activeStation);
      if (crimeType) params.append('crime_type', crimeType);
      if (statusFilter) params.append('status', statusFilter);
      if (dateStart) params.append('date_start', new Date(dateStart).toISOString());
      if (dateEnd) params.append('date_end', new Date(dateEnd).toISOString());
      if (idsParam) params.append('ids', idsParam);

      const res = await axios.get(`/firs?${params.toString()}`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setFirs(res.data);
    } catch (err) {
      console.error(err);
      setError('Failed to load case files from database.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCases();
  }, [accessToken, district, crimeType, statusFilter, dateStart, dateEnd, idsParam]);

  const filteredFirs = firs.filter(fir => {
    const term = searchQuery.toLowerCase();
    return (
      fir.fir_no.toLowerCase().includes(term) ||
      fir.station.toLowerCase().includes(term) ||
      fir.crime_type.toLowerCase().includes(term)
    );
  });

  const handleClearFilters = () => {
    setDistrict('');
    setCrimeType('');
    setStatusFilter('');
    setDateStart('');
    setDateEnd('');
    setSearchQuery('');
    navigate('/cases');
  };

  return (
    <div className="flex-1 flex overflow-hidden p-6 gap-6 flex-col lg:flex-row">
      
      {/* Left Side: Filter Form Card */}
      <aside className="w-full lg:w-72 bg-white border border-gov-border rounded-3xl p-5 shadow-sm shrink-0 flex flex-col gap-4 overflow-y-auto">
        <div className="flex items-center space-x-2 pb-3 border-b border-gov-border">
          <Filter className="h-4.5 w-4.5 text-gov-navy" />
          <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Search Filters</h3>
        </div>

        {/* Text Search */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">Text Search</label>
          <input
            type="text"
            placeholder="Search FIR / Station / Crime..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-slate-50 border border-gov-border rounded-xl px-3 py-2 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-gov-gold transition-colors"
          />
        </div>

        {/* District Filter */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">District Scope</label>
          {isDistrictScoped ? (
            <div className="px-3 py-2 bg-slate-50 border border-gov-border rounded-xl text-xs font-bold text-slate-700">
              {user.district}
            </div>
          ) : (
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              className="w-full bg-slate-50 border border-gov-border rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
            >
              <option value="">All Districts</option>
              <option value="Bengaluru Urban">Bengaluru Urban</option>
              <option value="Mysuru">Mysuru</option>
              <option value="Mangaluru">Mangaluru</option>
              <option value="Belagavi">Belagavi</option>
              <option value="Kalaburagi">Kalaburagi</option>
            </select>
          )}
        </div>

        {/* Crime Type Filter */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">Crime Category</label>
          <select
            value={crimeType}
            onChange={(e) => setCrimeType(e.target.value)}
            className="w-full bg-slate-50 border border-gov-border rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
          >
            <option value="">All Crimes</option>
            <option value="Theft">Theft</option>
            <option value="Cybercrime">Cybercrime</option>
            <option value="Cattle Theft">Cattle Theft</option>
            <option value="Murder">Murder</option>
            <option value="Assault">Assault</option>
            <option value="Robbery">Robbery</option>
          </select>
        </div>

        {/* Status Filter */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">Investigation Status</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full bg-slate-50 border border-gov-border rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
          >
            <option value="">All States</option>
            <option value="Under Investigation">Under Investigation</option>
            <option value="Solved">Solved</option>
            <option value="Chargesheet Filed">Chargesheet Filed</option>
            <option value="Closed">Closed</option>
          </select>
        </div>

        {/* Date Filters */}
        <div>
          <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">From Date</label>
          <input
            type="date"
            value={dateStart}
            onChange={(e) => setDateStart(e.target.value)}
            className="w-full bg-slate-50 border border-gov-border rounded-xl px-3 py-2 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
          />
        </div>

        <button
          onClick={handleClearFilters}
          className="w-full py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl transition-all border border-gov-border"
        >
          Clear All Filters
        </button>
      </aside>

      {/* Right Side: Tabular case results Card */}
      <main className="flex-1 bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col min-w-0">
        
        <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center justify-between shrink-0">
          <div className="flex items-center space-x-2">
            <FileText className="h-4.5 w-4.5 text-gov-navy" />
            <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">{filterTitle}</h3>
          </div>
          <button
            onClick={fetchCases}
            disabled={loading}
            className="flex items-center space-x-1.5 px-3 py-1 bg-white border border-gov-border hover:bg-slate-50 text-[9px] font-bold text-slate-600 rounded transition-colors"
          >
            <RefreshCw className={`h-2.5 w-2.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Sync DB</span>
          </button>
        </div>

        <div className="flex-1 overflow-auto p-5">
          {error && (
            <div className="mb-5 flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
              <AlertCircle className="h-5 w-5" />
              <span>{error}</span>
            </div>
          )}

          {loading ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
              <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
              <span>Retrieving case files from database...</span>
            </div>
          ) : filteredFirs.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
              <FileText className="h-10 w-10 text-slate-350" />
              <span>No case files match your query metrics.</span>
            </div>
          ) : (
            <div className="overflow-x-auto h-full">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-gov-border text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                    <th className="pb-3.5 pr-4">FIR Number</th>
                    <th className="pb-3.5 px-4">District Command</th>
                    <th className="pb-3.5 px-4">Station Precinct</th>
                    <th className="pb-3.5 px-4">Category</th>
                    <th className="pb-3.5 px-4">Date Reported</th>
                    <th className="pb-3.5 px-4">Status</th>
                    <th className="pb-3.5 pl-4 text-right">Dossier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredFirs.map((fir) => (
                    <tr 
                      key={fir.id} 
                      onClick={() => navigate(`/fir/${fir.id}`)}
                      className="hover:bg-slate-50/70 transition-colors cursor-pointer"
                    >
                      <td className="py-4 pr-4 text-gov-navy font-bold font-mono">{fir.fir_no}</td>
                      <td className="py-4 px-4 text-slate-700 font-semibold">{fir.district}</td>
                      <td className="py-4 px-4 text-slate-600">{fir.station}</td>
                      <td className="py-4 px-4">
                        <span className="inline-block px-2.5 py-0.5 rounded bg-slate-50 border border-gov-border text-[10px] font-bold text-slate-650">
                          {fir.crime_type}
                        </span>
                      </td>
                      <td className="py-4 px-4 text-slate-500 font-mono">
                        {new Date(fir.date_reported).toLocaleDateString('en-IN', {
                          day: '2-digit', month: 'short', year: 'numeric'
                        })}
                      </td>
                      <td className="py-4 px-4">
                        <span className={`inline-block px-2.5 py-0.5 rounded text-[9px] font-extrabold uppercase border ${
                          fir.status === 'Under Investigation' 
                            ? 'bg-amber-50 text-gov-gold border-gov-gold/30' 
                            : 'bg-emerald-50 text-emerald-600 border-emerald-250'
                        }`}>
                          {fir.status}
                        </span>
                      </td>
                      <td className="py-4 pl-4 text-right" onClick={(e) => e.stopPropagation()}>
                        <Link 
                          to={`/fir/${fir.id}`}
                          className="inline-block px-3 py-1.5 bg-gov-navy hover:bg-gov-navyLight text-white rounded-lg text-[10px] font-bold transition-colors"
                        >
                          View File
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
