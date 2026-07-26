import React, { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import L from 'leaflet';
import { 
  Users, Calendar, MapPin, 
  Layers, ShieldAlert, FileText, Activity 
} from 'lucide-react';
import { useAuth } from '../App';

export default function SyndicateDetail() {
  const { id } = useParams();
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const markersLayerRef = useRef(L.layerGroup());

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchDetail = async () => {
      setLoading(true);
      setError('');
      try {
        const res = await axios.get(`/network/syndicate/${id}`, {
          headers: { Authorization: `Bearer ${accessToken}` }
        });
        setDetail(res.data);
      } catch (err) {
        console.error(err);
        setError('Failed to retrieve syndicate profile details.');
      } finally {
        setLoading(false);
      }
    };
    if (accessToken && id) {
      fetchDetail();
    }
  }, [accessToken, id]);

  useEffect(() => {
    if (loading || error || !detail || !mapContainerRef.current) return;
    if (mapRef.current) return;

    const coordsList = detail.locations.map(loc => [loc.latitude, loc.longitude]);
    const center = coordsList.length > 0 ? coordsList[0] : [15.3173, 75.7139];
    const zoom = coordsList.length > 0 ? 10 : 7;

    const map = L.map(mapContainerRef.current, {
      center: center,
      zoom: zoom,
      zoomControl: false
    });
    
    L.control.zoom({ position: 'bottomright' }).addTo(map);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors'
    }).addTo(map);

    markersLayerRef.current.addTo(map);
    mapRef.current = map;

    detail.locations.forEach(loc => {
      const marker = L.circleMarker([loc.latitude, loc.longitude], {
        radius: 8,
        fillColor: '#C53030', // gov-red
        color: '#ffffff',
        weight: 1.5,
        fillOpacity: 0.8
      }).addTo(markersLayerRef.current);
      
      marker.bindTooltip(`
        <div class="p-1">
          <div class="font-bold text-slate-800">${loc.station}</div>
          <div class="text-[9px] text-slate-500 uppercase font-semibold">${loc.district}</div>
        </div>
      `, { direction: 'top' });
    });

    if (coordsList.length > 1) {
      map.fitBounds(coordsList, { padding: [30, 30] });
    }

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, [loading, error, detail]);

  return (
    <div className="flex-1 flex overflow-hidden p-6 gap-6 flex-col lg:flex-row">
      
      {error ? (
        <div className="flex items-center justify-center flex-1">
          <div className="flex items-center space-x-2 rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-gov-red">
            <ShieldAlert className="h-5 w-5" />
            <span>{error}</span>
          </div>
        </div>
      ) : loading ? (
        <div className="flex-1 flex flex-col items-center justify-center text-slate-500 text-xs gap-3">
          <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-gov-navy"></span>
          <span>Loading syndicate details...</span>
        </div>
      ) : (
        <>
          {/* Left Column: Syndicate details + Member Lists */}
          <aside className="w-full lg:w-80 flex flex-col gap-6 shrink-0 overflow-y-auto pr-1">
            
            {/* Member lists */}
            <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm">
              <div className="flex items-center space-x-3 mb-4 pb-4 border-b border-slate-100">
                <Users className="h-5 w-5 text-gov-navy" />
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Syndicate Members ({detail.members.length})</h3>
              </div>
              
              <div className="space-y-2.5">
                {detail.members.map((member, idx) => (
                  <div
                    key={member.id}
                    onClick={() => navigate(`/dashboard/network?suspect_id=${member.id}`)}
                    className="p-3 bg-slate-50 hover:bg-slate-100 border border-gov-border rounded-xl cursor-pointer transition-colors flex items-center justify-between group"
                  >
                    <div>
                      <p className="text-xs font-bold text-slate-700 group-hover:text-gov-navy transition-colors">{member.name}</p>
                      {member.aliases && (
                        <p className="text-[10px] text-gov-gold font-bold">"{member.aliases}"</p>
                      )}
                    </div>
                    
                    <div className="flex items-center space-x-2">
                      {member.centrality_score > 2.5 && (
                        <span className="px-1.5 py-0.5 rounded bg-red-50 border border-red-200 text-[8px] font-extrabold text-gov-red uppercase">
                          Ringleader
                        </span>
                      )}
                      <span className="text-[9px] font-bold text-slate-500 font-mono">
                        C: {member.centrality_score.toFixed(1)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Shared MO Patterns */}
            <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm">
              <div className="flex items-center space-x-3 mb-4 pb-4 border-b border-slate-100">
                <Layers className="h-5 w-5 text-gov-gold" />
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Modus Operandi Summary</h3>
              </div>

              <div className="space-y-3.5">
                {detail.mo_patterns.map((mo, idx) => (
                  <div key={idx} className="p-3.5 bg-slate-50 border border-gov-border rounded-xl space-y-1.5 text-[11px] text-slate-700">
                    <div className="flex items-center justify-between text-[10px] font-bold text-slate-500 pb-1 border-b border-slate-200/60">
                      <span className="uppercase text-gov-navy">Suspect: {mo.suspect_name}</span>
                    </div>
                    <p className="leading-relaxed font-sans mt-1">{mo.description}</p>
                  </div>
                ))}
              </div>
            </div>
          </aside>

          {/* Right Columns: Geographical Map + Incident Timeline */}
          <main className="flex-1 flex flex-col gap-6 min-w-0">
            
            {/* Map panel */}
            <div className="h-60 md:h-72 bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden relative">
              <div ref={mapContainerRef} className="h-full w-full bg-slate-50"></div>
            </div>

            {/* Incident Timeline listing */}
            <div className="flex-1 bg-white border border-gov-border rounded-3xl shadow-sm overflow-hidden flex flex-col">
              <div className="px-5 py-4 border-b border-gov-border bg-slate-50 flex items-center space-x-2">
                <Calendar className="h-4.5 w-4.5 text-gov-navy" />
                <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Incident Timelines</h3>
              </div>

              <div className="flex-1 overflow-auto p-5">
                {detail.timeline.length === 0 ? (
                  <p className="text-xs text-slate-400 text-center py-6">No incident records linked.</p>
                ) : (
                  <div className="relative border-l border-slate-200 ml-3 pl-5 py-2 space-y-5">
                    {detail.timeline.map((fir) => (
                      <div 
                        key={fir.id}
                        onClick={() => navigate(`/fir/${fir.id}`)}
                        className="relative group cursor-pointer"
                      >
                        {/* Dot indicator */}
                        <div className="absolute -left-[26px] top-1.5 h-3.5 w-3.5 rounded-full bg-white border-2 border-gov-navy group-hover:border-gov-gold transition-colors z-10 flex items-center justify-center">
                          <div className="h-1 w-1 rounded-full bg-gov-navy group-hover:bg-gov-gold"></div>
                        </div>

                        <div className="p-4 bg-slate-50 hover:bg-slate-100/80 border border-gov-border rounded-2xl transition-all flex flex-col sm:flex-row sm:items-center justify-between text-xs gap-3">
                          <div>
                            <div className="flex items-center space-x-2">
                              <span className="font-bold text-gov-navy font-mono group-hover:text-gov-gold transition-colors">{fir.fir_no}</span>
                              <span className="px-2 py-0.5 rounded bg-white border border-gov-border text-[9px] font-bold text-slate-500">{fir.crime_type}</span>
                            </div>
                            <p className="text-[10px] text-slate-500 mt-1 capitalize">{fir.station} • {fir.district}</p>
                          </div>

                          <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0">
                            <span className="font-mono text-slate-400 font-semibold">{fir.date}</span>
                            <span className={`inline-block px-2.5 py-0.5 rounded text-[8px] font-extrabold uppercase border ${
                              fir.status === 'Under Investigation' 
                                ? 'bg-amber-50 text-gov-gold border-gov-gold/30' 
                                : 'bg-emerald-50 text-emerald-600 border-emerald-200'
                            }`}>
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
          </main>
        </>
      )}
    </div>
  );
}
