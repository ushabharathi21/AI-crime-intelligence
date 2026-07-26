import React, { useEffect, useRef, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import * as d3 from 'd3';
import { 
  Shield, FileText, User, 
  MapPin, HelpCircle, Activity, ZoomIn, ZoomOut, RotateCcw
} from 'lucide-react';
import { useAuth } from '../App';

export default function NetworkGraph() {
  const { accessToken } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const suspectIdParam = searchParams.get('suspect_id');

  const svgRef = useRef(null);
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  
  // Panel States
  const [selectedSuspect, setSelectedSuspect] = useState(null);
  const [suspectDetails, setSuspectDetails] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState(false);

  const fetchGraph = async () => {
    setLoading(true);
    setError('');
    try {
      const url = suspectIdParam ? `/network/graph?suspect_id=${suspectIdParam}` : '/network/graph';
      const res = await axios.get(url, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      setGraphData(res.data);
    } catch (err) {
      console.error(err);
      setError('Failed to fetch suspect network topology.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGraph();
  }, [accessToken, suspectIdParam]);

  const handleNodeClick = async (node) => {
    if (node.type !== 'Suspect') return;
    
    setSelectedSuspect(node);
    setLoadingDetails(true);
    setSuspectDetails(null);
    
    try {
      const res = await axios.get(`/firs?ids=${node.id.replace('S-', '')}`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      });
      
      const linkedFirs = res.data;
      setSuspectDetails({
        name: node.label,
        aliases: node.aliases,
        centrality: node.centrality,
        community: node.community,
        firs: linkedFirs,
        mo_pattern: () => `Target Category: ${linkedFirs[0]?.crime_type || 'Theft'}. Operates in ${linkedFirs[0]?.station || 'local stations'}. Uses typical repeat entry weapon patterns.`
      });
    } catch (err) {
      console.error("Failed to load suspect details", err);
    } finally {
      setLoadingDetails(false);
    }
  };

  useEffect(() => {
    if (graphData.nodes.length === 0 || !svgRef.current) return;
    
    const svgEl = d3.select(svgRef.current);
    svgEl.selectAll("*").remove(); // Clear canvas
    
    const containerWidth = svgRef.current.clientWidth || 800;
    const containerHeight = svgRef.current.clientHeight || 550;
    
    const mainGroup = svgEl.append("g").attr("class", "zoom-container");
    
    const zoomBehavior = d3.zoom()
      .scaleExtent([0.3, 4])
      .on("zoom", (event) => {
        mainGroup.attr("transform", event.transform);
      });
      
    svgEl.call(zoomBehavior);

    const getRadius = (node) => {
      if (node.type === 'Suspect') {
        return 7 + (node.centrality || 1.0) * 5;
      }
      if (node.type === 'FIR') return 9;
      return 11;
    };

    const getNodeColor = (node) => {
      if (node.type === 'Suspect') {
        const colors = ["#8b5cf6", "#3b82f6", "#10b981", "#f59e0b", "#ec4899"];
        const index = (node.community || 1) % colors.length;
        return colors[index];
      }
      if (node.type === 'FIR') return "#0F2A4A"; // gov-navy
      return "#C9A227"; // gov-gold
    };

    const getLinkColor = (link) => {
      if (link.type === 'ASSOCIATED_WITH') return "rgba(197, 48, 48, 0.5)"; // red
      if (link.type === 'INVOLVED_IN') return "rgba(15, 42, 74, 0.3)"; // navy
      return "rgba(201, 162, 39, 0.3)"; // gold
    };

    const simulation = d3.forceSimulation(graphData.nodes)
      .force("link", d3.forceLink(graphData.edges).id(d => d.id).distance(120))
      .force("charge", d3.forceManyBody().strength(-200))
      .force("center", d3.forceCenter(containerWidth / 2, containerHeight / 2))
      .force("collision", d3.forceCollide().radius(d => getRadius(d) + 8));

    const link = mainGroup.append("g")
      .attr("class", "links")
      .selectAll("line")
      .data(graphData.edges)
      .enter()
      .append("line")
      .attr("stroke", d => getLinkColor(d))
      .attr("stroke-width", d => d.type === 'ASSOCIATED_WITH' ? 2 : 1.2)
      .attr("stroke-dasharray", d => d.type === 'OCCURRED_AT' ? "4 4" : "none");

    const node = mainGroup.append("g")
      .attr("class", "nodes")
      .selectAll("g")
      .data(graphData.nodes)
      .enter()
      .append("g")
      .attr("class", "node-group cursor-pointer")
      .call(d3.drag()
        .on("start", (event, d) => {
          if (!event.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on("drag", (event, d) => {
          d.fx = event.x;
          d.fy = event.y;
        })
        .on("end", (event, d) => {
          if (!event.active) simulation.alphaTarget(0);
          d.fx = null;
          d.fy = null;
        })
      )
      .on("click", (event, d) => {
        handleNodeClick(d);
      });

    node.append("circle")
      .attr("r", d => getRadius(d))
      .attr("fill", d => getNodeColor(d))
      .attr("stroke", d => d.type === 'Suspect' && d.id === `S-${suspectIdParam}` ? "#0F2A4A" : "#FFFFFF")
      .attr("stroke-width", d => d.type === 'Suspect' && d.id === `S-${suspectIdParam}` ? 2.5 : 1.5);

    node.append("text")
      .attr("dx", d => getRadius(d) + 4)
      .attr("dy", ".35em")
      .text(d => d.label)
      .attr("fill", "#2D3748") // gov-text
      .attr("font-size", "9px")
      .attr("font-weight", d => d.type === 'Suspect' && d.centrality > 2.5 ? "bold" : "normal")
      .style("pointer-events", "none");

    simulation.on("tick", () => {
      link
        .attr("x1", d => d.source.x)
        .attr("y1", d => d.source.y)
        .attr("x2", d => d.target.x)
        .attr("y2", d => d.target.y);

      node
        .attr("transform", d => `translate(${d.x}, ${d.y})`);
    });

    d3.select("#zoom-in").on("click", () => {
      svgEl.transition().call(zoomBehavior.scaleBy, 1.3);
    });
    d3.select("#zoom-out").on("click", () => {
      svgEl.transition().call(zoomBehavior.scaleBy, 0.7);
    });
    d3.select("#zoom-reset").on("click", () => {
      svgEl.transition().call(zoomBehavior.transform, d3.zoomIdentity);
    });

    return () => {
      simulation.stop();
    };
  }, [graphData]);

  return (
    <div className="flex-1 flex overflow-hidden flex-col lg:flex-row p-6 gap-6 h-full relative">
      
      {/* Graph Canvas Panel */}
      <main className="flex-1 bg-white border border-gov-border rounded-3xl shadow-sm relative overflow-hidden h-full min-h-[400px]">
        <svg ref={svgRef} className="h-full w-full bg-slate-50"></svg>
        
        {/* Zoom controls */}
        <div className="absolute bottom-4 left-4 p-2 bg-white/95 border border-gov-border rounded-xl shadow flex space-x-1 z-20">
          <button id="zoom-in" className="p-2 hover:bg-slate-100 rounded-lg text-slate-500 hover:text-gov-navy transition-colors">
            <ZoomIn className="h-4 w-4" />
          </button>
          <button id="zoom-out" className="p-2 hover:bg-slate-100 rounded-lg text-slate-500 hover:text-gov-navy transition-colors">
            <ZoomOut className="h-4 w-4" />
          </button>
          <button id="zoom-reset" className="p-2 hover:bg-slate-100 rounded-lg text-slate-500 hover:text-gov-navy transition-colors">
            <RotateCcw className="h-4 w-4" />
          </button>
        </div>

        {/* Legend */}
        <div className="absolute bottom-4 right-4 p-4 bg-white/95 border border-gov-border rounded-2xl shadow z-20 text-xs max-w-xs">
          <h4 className="font-extrabold uppercase text-gov-navy mb-2 pb-1.5 border-b border-gov-border flex items-center space-x-1.5">
            <Activity className="h-3.5 w-3.5 text-gov-gold" />
            <span>Legend</span>
          </h4>
          <div className="space-y-2 text-[10px] font-bold">
            <div className="flex items-center space-x-2">
              <div className="h-3 w-3 rounded-full bg-violet-500"></div>
              <span className="text-slate-650 uppercase">Suspect (Community 1)</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className="h-3 w-3 rounded-full bg-blue-500"></div>
              <span className="text-slate-650 uppercase">Suspect (Community 2)</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className="h-3 w-3 rounded-full bg-gov-navy"></div>
              <span className="text-slate-655 uppercase">FIR Case Record</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className="h-3 w-3 rounded-full bg-gov-gold"></div>
              <span className="text-slate-655 uppercase">Police Precinct Location</span>
            </div>
            <div className="flex items-center space-x-2 pt-1 border-t border-slate-100">
              <div className="w-5 h-0.5 bg-red-400"></div>
              <span className="text-slate-650 uppercase">ASSOCIATED_WITH (Shared FIR)</span>
            </div>
          </div>
        </div>
      </main>

      {/* Right Drawer: Suspect Dossier details */}
      <aside className="w-full lg:w-80 bg-white border border-gov-border rounded-3xl p-5 shadow-sm shrink-0 flex flex-col overflow-y-auto">
        {!selectedSuspect ? (
          <div className="flex flex-col items-center justify-center flex-1 text-slate-400 text-center py-12">
            <HelpCircle className="h-10 w-10 text-slate-300 mb-3" />
            <p className="text-xs font-semibold uppercase tracking-wider">Select suspect node</p>
            <p className="text-[10px] text-slate-400 mt-1 max-w-[180px]">Click a suspect circle marker in the graph to retrieve their relational dossier profile.</p>
          </div>
        ) : loadingDetails ? (
          <div className="flex flex-col items-center justify-center flex-1 text-slate-400 text-xs gap-3">
            <span className="h-6 w-6 animate-spin rounded-full border-2 border-slate-350 border-t-gov-navy"></span>
            <span>Loading suspect dossier...</span>
          </div>
        ) : (
          <div className="space-y-6 text-xs text-slate-700">
            <div className="pb-3 border-b border-gov-border">
              <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest">Suspect Dossier</span>
              <h3 className="text-base font-bold font-serif text-gov-navy mt-1 leading-snug">{suspectDetails.name}</h3>
              {suspectDetails.aliases && (
                <p className="text-[11px] text-gov-gold font-bold mt-1">Alias: "{suspectDetails.aliases}"</p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 bg-slate-50 border border-gov-border rounded-xl">
                <span className="text-[9px] text-slate-500 block uppercase">Centrality</span>
                <span className="text-sm font-bold text-gov-navy font-mono">{suspectDetails.centrality.toFixed(1)}</span>
              </div>
              <div className="p-3 bg-slate-50 border border-gov-border rounded-xl">
                <span className="text-[9px] text-slate-500 block uppercase">Community</span>
                <span className="text-sm font-bold text-gov-gold font-mono">#{suspectDetails.community}</span>
              </div>
            </div>

            <div className="p-3.5 bg-slate-50 border border-gov-border rounded-xl">
              <h4 className="text-[10px] font-bold text-gov-navy uppercase tracking-wider mb-1 flex items-center space-x-1.5">
                <Shield className="h-3.5 w-3.5 text-gov-gold" />
                <span>Modus Operandi Summary</span>
              </h4>
              <p className="text-[11px] text-slate-600 leading-relaxed font-sans">
                {suspectDetails.mo_pattern()}
              </p>
            </div>

            <div className="space-y-3">
              <h4 className="text-[10px] font-bold text-gov-navy uppercase tracking-wider flex items-center space-x-1.5">
                <FileText className="h-3.5 w-3.5 text-gov-navy" />
                <span>Linked FIRs ({suspectDetails.firs.length})</span>
              </h4>
              
              <div className="space-y-2">
                {suspectDetails.firs.map((fir) => (
                  <div 
                    key={fir.id}
                    onClick={() => navigate(`/fir/${fir.id}`)}
                    className="p-3 bg-slate-50 hover:bg-slate-100 border border-gov-border rounded-xl cursor-pointer transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-gov-navy font-mono text-[10px]">{fir.fir_no}</span>
                      <span className="text-[9px] text-slate-400 font-mono">
                        {new Date(fir.date_reported).toLocaleDateString('en-IN', {
                          day: 'numeric', month: 'short'
                        })}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[10px]">
                      <span className="text-slate-650 font-semibold">{fir.crime_type}</span>
                      <span className="text-slate-500 capitalize">{fir.station}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </aside>

      <style>{`
        .pulse-node {
          animation: d3NodePulse 2s infinite;
        }
        @keyframes d3NodePulse {
          0% {
            stroke-opacity: 0.8;
            stroke-width: 1.5px;
          }
          50% {
            stroke-opacity: 0.4;
            stroke-width: 4px;
            stroke: #C53030;
          }
          100% {
            stroke-opacity: 0.8;
            stroke-width: 1.5px;
          }
        }
      `}</style>
    </div>
  );
}
