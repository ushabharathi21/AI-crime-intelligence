import React, { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import L from 'leaflet';
import { 
  ShieldAlert, MapPin, 
  AlertCircle, Activity 
} from 'lucide-react';
import { useAuth } from '../App';

const KARNATAKA_CENTER = [15.3173, 75.7139];
const STATE_ZOOM = 7;

const DISTRICT_CENTERS = {
  "Bengaluru Urban": [12.9716, 77.5946],
  "Mysuru": [12.2958, 76.6394],
  "Mangaluru": [12.9141, 74.8560],
  "Belagavi": [15.8497, 74.4977],
  "Kalaburagi": [17.3297, 76.8343]
};

export default function PredictiveMap() {
  const { user, accessToken } = useAuth();
  
  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(L.layerGroup());

  const [district, setDistrict] = useState('');
  const [riskScores, setRiskScores] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  
  const [hoveredStation, setHoveredStation] = useState(null);
  const [clickedStation, setClickedStation] = useState(null);

  const isDistrictScoped = ['DISTRICT_OFFICER', 'INVESTIGATOR'].includes(user?.role);
  const activeDistrict = isDistrictScoped ? user.district : district;

  const fetchRiskScores = async (distName) => {
    if (!distName) return;
    setLoading(true);
    setError('');
    try {
      const res = await axios.get(`/predictive/risk-scores?district=${distName}`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setRiskScores(res.data);
    } catch (err) {
      console.error(err);
      setError('Failed to calculate predictive risk scores.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!mapContainerRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: KARNATAKA_CENTER,
      zoom: STATE_ZOOM,
      zoomControl: false
    });

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors'
    }).addTo(map);

    layerGroupRef.current.addTo(map);
    mapRef.current = map;

    if (activeDistrict) {
      setDistrict(activeDistrict);
      map.setView(DISTRICT_CENTERS[activeDistrict], 10);
      fetchRiskScores(activeDistrict);
    }

    return () => {
      map.remove();
    };
  }, []);

  const handleDistrictChange = (distName) => {
    setDistrict(distName);
    setClickedStation(null);
    setHoveredStation(null);
    setRiskScores([]);
    
    const map = mapRef.current;
    if (map && distName) {
      map.setView(DISTRICT_CENTERS[distName], 10);
      fetchRiskScores(distName);
    } else if (map) {
      map.setView(KARNATAKA_CENTER, STATE_ZOOM);
    }
  };

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    layerGroupRef.current.clearLayers();

    const getRiskColor = (score) => {
      if (score > 65) return "#C53030"; // gov-red
      if (score > 30) return "#C9A227"; // gov-gold
      return "#10b981"; // emerald-500
    };

    riskScores.forEach(scoreData => {
      const circle = L.circle([scoreData.latitude, scoreData.longitude], {
        radius: 2800,
        fillColor: getRiskColor(scoreData.risk_score),
        color: getRiskColor(scoreData.risk_score),
        weight: 1.5,
        opacity: 0.8,
        fillOpacity: 0.25
      }).addTo(layerGroupRef.current);

      circle.bindTooltip(`
        <div class="font-bold text-slate-800">${scoreData.station}</div>
        <div class="text-[10px] text-slate-500">Risk Score: <span class="font-bold text-gov-navy">${scoreData.risk_score}%</span></div>
      `, { direction: 'top' });

      circle.on('mouseover', () => {
        setHoveredStation(scoreData);
      });

      circle.on('click', () => {
        setClickedStation(scoreData);
      });
    });

  }, [riskScores]);

  return (
    <div className="flex-1 flex overflow-hidden p-6 gap-6 flex-col lg:flex-row h-full">
      
      {/* Left Sidebar */}
      <aside className="w-full lg:w-90 flex flex-col gap-6 shrink-0 overflow-y-auto pr-1">
        
        {/* District Selector & Disclaimer Card */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm space-y-4">
          <div>
            <h2 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Predictive Modeling</h2>
            <p className="text-[10px] text-slate-500 font-bold uppercase mt-0.5">Probabilistic Location density</p>
          </div>

          <div>
            <label className="block text-[10px] font-bold text-slate-550 uppercase mb-1.5">Select Command scope</label>
            {isDistrictScoped ? (
              <div className="px-3.5 py-2 bg-slate-50 border border-gov-border rounded-xl text-xs font-bold text-slate-700">
                {user.district}
              </div>
            ) : (
              <select
                value={district}
                onChange={(e) => handleDistrictChange(e.target.value)}
                className="w-full bg-slate-50 border border-gov-border rounded-xl px-3.5 py-2.5 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
              >
                <option value="">Select Target District...</option>
                <option value="Bengaluru Urban">Bengaluru Urban</option>
                <option value="Mysuru">Mysuru</option>
                <option value="Mangaluru">Mangaluru</option>
                <option value="Belagavi">Belagavi</option>
                <option value="Kalaburagi">Kalaburagi</option>
              </select>
            )}
          </div>
        </div>

        {/* Ethical advisory disclaimer */}
        <div className="bg-blue-50 border border-blue-200 rounded-3xl p-5 shadow-sm text-xs">
          <div className="flex items-start space-x-3 text-blue-800">
            <AlertCircle className="h-5 w-5 shrink-0 text-blue-700 mt-0.5" />
            <div className="space-y-1">
              <span className="font-extrabold uppercase tracking-wider block text-[10px]">Probabilistic Advisory Disclaimer</span>
              <p className="leading-relaxed text-slate-650 font-medium">
                This dashboard displays crime density models based on historical aggregates and suspect PageRank centralities.
              </p>
              <p className="leading-relaxed font-bold text-amber-700">
                This is NOT a live tracking, surveillance, or real-time patrol dispatch console.
              </p>
            </div>
          </div>
        </div>

        {/* Factors Breakdown panel */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm flex-1 flex flex-col overflow-hidden">
          <div className="flex items-center space-x-2 pb-3 border-b border-gov-border mb-3">
            <Activity className="h-4.5 w-4.5 text-gov-navy" />
            <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider">Explainability Panel</h3>
          </div>

          <div className="flex-1 overflow-y-auto space-y-4 pr-1">
            {loading ? (
              <p className="text-xs text-slate-500 text-center py-6">Computing density models...</p>
            ) : error ? (
              <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-[10px] text-gov-red">
                {error}
              </div>
            ) : !activeDistrict ? (
              <p className="text-xs text-slate-400 text-center py-6">Select a district command above to map factors.</p>
            ) : (
              <div className="space-y-4">
                <div className="space-y-2">
                  {riskScores.map((scoreData) => (
                    <div
                      key={scoreData.station}
                      onClick={() => setClickedStation(scoreData)}
                      onMouseEnter={() => setHoveredStation(scoreData)}
                      className={`p-3 border rounded-xl cursor-pointer transition-all flex items-center justify-between ${
                        clickedStation?.station === scoreData.station
                          ? 'bg-slate-50 border-gov-navy'
                          : 'bg-white border-gov-border hover:border-slate-300'
                      }`}
                    >
                      <div>
                        <p className="text-xs font-bold text-slate-700">{scoreData.station}</p>
                        <p className="text-[9px] text-slate-400 uppercase mt-0.5">Precinct Radius: 2.8km</p>
                      </div>

                      <span className={`px-2.5 py-1 rounded text-xs font-mono font-extrabold border ${
                        scoreData.risk_score > 65 ? 'bg-red-50 text-gov-red border-red-200' :
                        scoreData.risk_score > 30 ? 'bg-amber-50 text-gov-gold border-gov-gold/30' :
                        'bg-emerald-50 text-emerald-600 border-emerald-200'
                      }`}>
                        {scoreData.risk_score}%
                      </span>
                    </div>
                  ))}
                </div>

                {(clickedStation || hoveredStation) && (
                  <div className="p-4 bg-slate-50 border border-gov-border rounded-2xl space-y-3 shadow shadow-sm">
                    <div className="pb-2 border-b border-gov-border flex items-center justify-between">
                      <h4 className="text-xs font-bold text-gov-navy truncate max-w-[180px]">
                        {(clickedStation || hoveredStation).station}
                      </h4>
                      <span className="text-[9px] font-bold text-slate-400 uppercase">Risk Drivers</span>
                    </div>

                    <div className="space-y-2.5 text-[11px] text-slate-650">
                      {(clickedStation || hoveredStation).contributing_factors.map((factor, idx) => (
                        <div key={idx} className="flex items-start space-x-2">
                          <span className="h-4.5 w-4.5 rounded-full bg-slate-200 text-gov-navy flex items-center justify-center font-bold text-[9px] shrink-0 mt-0.5 border border-gov-border">
                            {idx+1}
                          </span>
                          <span className="leading-relaxed font-sans">{factor}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </aside>

      {/* Map display */}
      <main className="flex-1 bg-white border border-gov-border rounded-3xl overflow-hidden shadow-sm relative min-h-[400px]">
        <div ref={mapContainerRef} className="h-full w-full bg-slate-50"></div>

        {/* Legend */}
        <div className="absolute bottom-4 left-4 p-4 bg-white/95 border border-gov-border rounded-2xl shadow z-20 max-w-xs text-xs">
          <h4 className="font-extrabold uppercase text-gov-navy mb-2.5 pb-1.5 border-b border-gov-border flex items-center space-x-1.5">
            <Activity className="h-3.5 w-3.5 text-gov-gold" />
            <span>Density Probability Legend</span>
          </h4>
          <div className="space-y-2">
            <div className="flex items-center space-x-2.5">
              <div className="h-3.5 w-3.5 rounded-full bg-red-500/20 border border-red-500"></div>
              <span className="text-[9px] text-slate-700 uppercase font-bold">High Density Probability (&gt;65%)</span>
            </div>
            
            <div className="flex items-center space-x-2.5">
              <div className="h-3.5 w-3.5 rounded-full bg-amber-500/20 border border-amber-400"></div>
              <span className="text-[9px] text-slate-700 uppercase font-bold">Medium Density Probability (30-65%)</span>
            </div>

            <div className="flex items-center space-x-2.5">
              <div className="h-3.5 w-3.5 rounded-full bg-emerald-500/20 border border-emerald-450"></div>
              <span className="text-[9px] text-slate-700 uppercase font-bold">Low Density Probability (&lt;30%)</span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
