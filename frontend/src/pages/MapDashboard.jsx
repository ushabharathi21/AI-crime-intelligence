import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import L from 'leaflet';
import * as d3 from 'd3';
import { 
  ArrowLeft, RefreshCw, MapPin, ChevronRight,
  AlertTriangle, Eye, ShieldAlert, Award
} from 'lucide-react';

import { useAuth } from '../App';

export default function MapDashboard() {
  const { accessToken, user } = useAuth();
  const navigate = useNavigate();

  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const stationMarkersRef = useRef(L.layerGroup());
  const d3OverlayRef = useRef(null);

  // States
  const [district, setDistrict] = useState('');
  const [stations, setStations] = useState([]);
  const [trendAlerts, setTrendAlerts] = useState([]);
  const [loadingMap, setLoadingMap] = useState(false);
  const [error, setError] = useState('');
  const [hotspotsData, setHotspotsData] = useState({ clusters: [] });

  const isScoped = ['DISTRICT_OFFICER', 'INVESTIGATOR', 'STATION_OFFICER'].includes(user?.role);
  const activeDistrict = isScoped ? user.district : district;
  const activeStation  = user?.role === 'STATION_OFFICER' ? user.station : null;


  const fetchStationsAndTrends = async (distName) => {
    if (!distName) return;
    setLoadingMap(true);
    setError('');
    try {
      // Build URL — station officers get filtered to their station only
      let url = `/firs?district=${encodeURIComponent(distName)}`;
      if (activeStation) url += `&station=${encodeURIComponent(activeStation)}`;

      const res = await axios.get(url, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      
      // Parse stations list dynamically
      const stationsMap = {};
      res.data.forEach(fir => {
        if (!stationsMap[fir.station]) {
          stationsMap[fir.station] = {
            name: fir.station,
            count: 0,
            latitude: fir.latitude,
            longitude: fir.longitude
          };
        }
        stationsMap[fir.station].count += 1;
      });
      setStations(Object.values(stationsMap));

      // 2. Fetch DBSCAN Hotspots
      const hotspotsRes = await axios.get(`/analytics/hotspots?district=${distName}&time_window_days=180`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setHotspotsData(hotspotsRes.data);

    } catch (err) {
      console.error(err);
      setError('Failed to query geographical intelligence data.');
    } finally {
      setLoadingMap(false);
    }
  };

  const fetchGlobalTrends = async () => {
    try {
      const res = await axios.get('/analytics/trend-alerts', {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setTrendAlerts(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  // 1. Map Initialization — ONLY sets up the Leaflet instance.
  //    Does NOT fetch data here because accessToken is null at mount time.
  useEffect(() => {
    if (!mapContainerRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [15.3173, 75.7139],
      zoom: 7,
      zoomControl: false
    });

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors'
    }).addTo(map);

    stationMarkersRef.current.addTo(map);
    mapRef.current = map;

    // Create D3 SVG pane overlay
    L.svg({ clickable: true }).addTo(map);
    const overlay = d3.select(map.getPanes().overlayPane).select('svg');
    d3OverlayRef.current = overlay.append('g').attr('class', 'leaflet-zoom-hide d3-hotspots');

    return () => { map.remove(); };
  }, []);

  // 2. Once accessToken is available, fetch trend alerts (all roles)
  useEffect(() => {
    if (!accessToken) return;
    fetchGlobalTrends();
  }, [accessToken]);

  // 3. Auto-load scoped district for District Officer / Investigator / Station Officer
  //    Runs whenever accessToken OR activeDistrict becomes available.
  //    This is the fix: accessToken was null on mount, so the old init useEffect
  //    was firing fetchStationsAndTrends with a null token → 401 → blank map.
  useEffect(() => {
    if (!accessToken || !activeDistrict || !mapRef.current) return;
    const centers = {
      'Bengaluru Urban': [12.9716, 77.5946],
      'Mysuru':          [12.2958, 76.6394],
      'Mangaluru':       [12.9141, 74.8560],
      'Belagavi':        [15.8497, 74.4977],
      'Kalaburagi':      [17.3297, 76.8343],
    };
    if (centers[activeDistrict]) {
      mapRef.current.setView(centers[activeDistrict], 10);
    }
    fetchStationsAndTrends(activeDistrict);
  }, [accessToken, activeDistrict]);


  // Zoom + fetch helper (used by the dropdown only)
  const handleZoomToDistrict = (distName) => {
    const centers = {
      'Bengaluru Urban': [12.9716, 77.5946],
      'Mysuru':          [12.2958, 76.6394],
      'Mangaluru':       [12.9141, 74.8560],
      'Belagavi':        [15.8497, 74.4977],
      'Kalaburagi':      [17.3297, 76.8343],
    };
    const map = mapRef.current;
    if (map && centers[distName]) {
      map.setView(centers[distName], 10);
      fetchStationsAndTrends(distName);
    }
  };

  // Dropdown select handler (SCRB Admin only — scoped roles have district locked)
  // Only updates state here. Effect 3 watches [accessToken, activeDistrict] and
  // calls fetchStationsAndTrends automatically — no direct call needed.
  const handleDistrictSelect = (e) => {
    const distName = e.target.value;
    setDistrict(distName);
    setStations([]);
    setHotspotsData({ clusters: [] });
    setError('');
    if (!distName && mapRef.current) {
      // Reset to Karnataka overview when district is cleared
      mapRef.current.setView([15.3173, 75.7139], 7);
    }
  };

  // 2. Render Station Pins & D3 Pulsing Circles
  useEffect(() => {
    const map = mapRef.current;
    const gGroup = d3OverlayRef.current;
    if (!map || !gGroup) return;

    // Clear old station markers
    stationMarkersRef.current.clearLayers();
    gGroup.selectAll("*").remove();

    // Render Station Markers (amber circles)
    stations.forEach(st => {
      const marker = L.circleMarker([st.latitude, st.longitude], {
        radius: 8,
        fillColor: '#C9A227', // gov-gold
        color: '#ffffff',
        weight: 1.5,
        fillOpacity: 0.85
      }).addTo(stationMarkersRef.current);

      marker.bindTooltip(`
        <div class="p-1">
          <div class="font-bold text-slate-800">${st.name}</div>
          <div class="text-[10px] text-slate-500 font-semibold mt-0.5">${st.count} Incidents reported</div>
        </div>
      `, { direction: 'top' });

      marker.on('click', () => {
        navigate(`/cases?district=${activeDistrict}&status=&crime_type=`);
      });
    });

    // Render D3 Pulsing Hotspots (Red pulsing overlays)
    const updateHotspotsPosition = () => {
      const clusters = hotspotsData.clusters || [];
      
      const selection = gGroup.selectAll("g.hotspot")
        .data(clusters, d => d.cluster_id);

      // Enter
      const enter = selection.enter()
        .append("g")
        .attr("class", "hotspot cursor-pointer")
        .on("click", (event, d) => {
          navigate(`/cases?ids=${d.fir_ids.join(',')}&title=Hotspot%20Cluster%20Incidents`);
        });

      // Concentric circles for pulse animation
      enter.append("circle")
        .attr("class", "pulse-ring")
        .attr("fill", "rgba(197, 48, 48, 0.15)")
        .attr("stroke", "rgba(197, 48, 48, 0.6)")
        .attr("stroke-width", 1.5);

      enter.append("circle")
        .attr("class", "center-dot")
        .attr("r", 6)
        .attr("fill", "#C53030")
        .attr("stroke", "#ffffff")
        .attr("stroke-width", 1);

      // Merge & Update positions
      const merged = selection.merge(enter);

      merged.each(function(d) {
        const latLng = new L.LatLng(d.center_latitude, d.center_longitude);
        const point = map.latLngToLayerPoint(latLng);
        d3.select(this).attr("transform", `translate(${point.x}, ${point.y})`);
      });

      // Scale pulse size by cluster incident size
      merged.select("circle.pulse-ring")
        .attr("r", d => 14 + d.incident_count * 2.5);

      selection.exit().remove();
    };

    updateHotspotsPosition();
    map.on("zoomend moveend viewreset", updateHotspotsPosition);

    return () => {
      map.off("zoomend moveend viewreset", updateHotspotsPosition);
    };

  }, [stations, hotspotsData]);

  return (
    <div className="flex-1 flex overflow-hidden flex-col lg:flex-row p-6 gap-6">
      
      {/* Left panel: Directory + Trend Alerts */}
      <aside className="w-full lg:w-96 flex flex-col gap-6 shrink-0 overflow-y-auto pr-1">
        
        {/* District selector card */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm space-y-4">
          <div>
            <h2 className="text-sm font-bold text-gov-navy uppercase tracking-wider">Geospatial Intelligence</h2>
            <p className="text-[10px] text-slate-500 font-bold mt-1 uppercase">DBSCAN Hotspot Mapping</p>
          </div>

          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1.5">Select Command scope</label>
            {isScoped ? (
              <div className="px-3.5 py-2 bg-slate-50 border border-gov-border rounded-xl text-xs font-bold text-slate-700">
                {user.district}
              </div>
            ) : (
              <select
                value={district}
                onChange={handleDistrictSelect}
                className="w-full bg-slate-50 border border-gov-border rounded-xl px-3.5 py-2.5 text-xs text-slate-700 focus:outline-none focus:border-gov-gold transition-colors"
              >
                <option value="">Choose District...</option>
                <option value="Bengaluru Urban">Bengaluru Urban</option>
                <option value="Mysuru">Mysuru</option>
                <option value="Mangaluru">Mangaluru</option>
                <option value="Belagavi">Belagavi</option>
                <option value="Kalaburagi">Kalaburagi</option>
              </select>
            )}
          </div>
        </div>

        {/* Emerging trend alerts */}
        <div className="bg-white border border-gov-border rounded-3xl p-5 shadow-sm flex-1 flex flex-col overflow-hidden">
          <h3 className="text-xs font-bold text-gov-navy uppercase tracking-wider pb-3 border-b border-gov-border mb-3 flex items-center space-x-2">
            <AlertTriangle className="h-4.5 w-4.5 text-gov-gold" />
            <span>Emerging Trend Alerts ({trendAlerts.length})</span>
          </h3>

          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {trendAlerts.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-8">No historical crime spike thresholds breached.</p>
            ) : (
              trendAlerts.map((alert, idx) => (
                <div
                  key={idx}
                  onClick={() => navigate(`/cases?district=${alert.district}&crime_type=${alert.crime_type}&title=Emerging%20Trend%20Alert`)}
                  className="p-3.5 bg-red-50/50 hover:bg-red-50 border border-red-200 rounded-2xl cursor-pointer transition-all flex flex-col justify-between"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-gov-red text-xs">{alert.crime_type} Spike</span>
                    <span className="px-2 py-0.5 rounded bg-red-100 border border-red-200 text-[8px] font-extrabold text-gov-red uppercase">
                      {alert.growth_factor}x growth
                    </span>
                  </div>
                  <p className="text-[10px] text-slate-600 mt-1 capitalize">{alert.district} District Command</p>
                  <div className="mt-2.5 pt-2 border-t border-red-100 flex items-center justify-between text-[9px] font-bold text-gov-red uppercase tracking-wider">
                    <span>Inspect Trend Cases</span>
                    <ChevronRight className="h-3 w-3" />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </aside>

      {/* Right panel: Leaflet Map Container */}
      <main className="flex-1 bg-white border border-gov-border rounded-3xl overflow-hidden shadow-sm relative min-h-[400px]">
        <div ref={mapContainerRef} className="h-full w-full bg-slate-50"></div>
        
        {/* Hotspot legend overlay */}
        <div className="absolute bottom-4 left-4 p-4 bg-white/95 border border-gov-border rounded-2xl shadow-xl z-20 max-w-xs text-xs">
          <h4 className="font-extrabold uppercase text-gov-navy mb-2 pb-1.5 border-b border-gov-border flex items-center space-x-1.5">
            <Award className="h-3.5 w-3.5 text-gov-gold" />
            <span>Map Symbology</span>
          </h4>
          <div className="space-y-2.5">
            <div className="flex items-center space-x-2.5">
              <div className="h-3.5 w-3.5 rounded-full bg-gov-gold border border-white shadow"></div>
              <span className="text-[9px] text-slate-700 uppercase font-bold">Police Station Precinct Pin</span>
            </div>
            
            <div className="flex items-center space-x-2.5">
              <div className="h-4 w-4 rounded-full bg-gov-red/20 border border-gov-red flex items-center justify-center">
                <div className="h-1.5 w-1.5 rounded-full bg-gov-red"></div>
              </div>
              <span className="text-[9px] text-slate-700 uppercase font-bold">DBSCAN Hotspot Cluster (Pulsing)</span>
            </div>
          </div>
        </div>

        {error && (
          <div className="absolute top-4 left-4 right-4 bg-red-50 border border-red-200 text-gov-red px-4 py-3 rounded-xl z-20 text-xs font-bold shadow flex items-center space-x-2">
            <ShieldAlert className="h-4.5 w-4.5" />
            <span>{error}</span>
          </div>
        )}
      </main>

      <style>{`
        /* D3 pulse ring animation */
        .pulse-ring {
          animation: d3Pulse 2s infinite ease-out;
          transform-origin: center;
        }
        @keyframes d3Pulse {
          0% {
            transform: scale(0.6);
            opacity: 0.9;
          }
          100% {
            transform: scale(1.4);
            opacity: 0;
          }
        }
      `}</style>
    </div>
  );
}
