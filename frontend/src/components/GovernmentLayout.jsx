import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { 
  Shield, LogOut, Home, Map, FileText, 
  Share2, Users, TrendingUp, AlertOctagon, Scale 
} from 'lucide-react';
import { useAuth } from '../App';

export default function GovernmentLayout({ children }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const menuItems = [
    { name: 'Dashboard Home', path: '/dashboard', icon: Home },
    { name: 'Geospatial Map', path: '/dashboard/map', icon: Map },
    { name: 'Case Files DB', path: '/cases', icon: FileText },
    { name: 'Suspect Network', path: '/dashboard/network', icon: Share2 },
    { name: 'Organized Syndicates', path: '/dashboard/syndicates', icon: Users },
    { name: 'Predictive Risk Map', path: '/dashboard/predictive', icon: TrendingUp },
    { name: 'Anomaly Queue', path: '/dashboard/anomaly-queue', icon: AlertOctagon },
    { name: 'Governance & Audits', path: '/dashboard/governance', icon: Scale },
  ];

  return (
    <div className="flex h-screen w-screen flex-col bg-gov-bg text-gov-text font-sans overflow-hidden">
      
      {/* Official Government Header Bar */}
      <header className="bg-gov-navy text-white px-6 py-3 flex items-center justify-between shrink-0 shadow-md border-b-2 border-gov-gold z-30">
        
        {/* Left emblem and titles */}
        <div className="flex items-center space-x-3">
          <div className="p-2 bg-gov-navyLight border border-gov-gold/30 rounded-lg">
            <Shield className="h-7 w-7 text-gov-gold" />
          </div>
          <div>
            <div className="text-[10px] uppercase font-bold tracking-widest text-gov-gold">
              Government of Karnataka • State Police
            </div>
            <h1 className="text-base font-bold font-serif tracking-tight leading-tight">
              SCRB Crime Intelligence & Analytical Platform
            </h1>
          </div>
        </div>

        {/* Right user profile status badge */}
        <div className="flex items-center space-x-4">
          <div className="hidden md:flex flex-col text-right text-xs">
            <span className="font-bold text-slate-100">{user?.username}</span>
            <span className="text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
              {user?.role === 'STATION_OFFICER'
                ? `${user.station} Command`
                : user?.district
                ? `${user.district} Command`
                : 'State-wide Command'}
            </span>
          </div>

          {/* Role badge */}
          <span className="px-2.5 py-0.5 rounded bg-gov-gold/25 border border-gov-gold text-[9px] font-extrabold text-gov-gold uppercase tracking-wider">
            {user?.role}
          </span>

          {/* Logout */}
          <button
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="p-2 rounded-lg bg-gov-navyLight hover:bg-gov-red text-slate-300 hover:text-white transition-colors"
            title="Secure Session Logout"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Main body wrapper */}
      <div className="flex-1 flex overflow-hidden">
        
        {/* Sidebar navigation */}
        <aside className="w-64 bg-gov-panel border-r border-gov-border shrink-0 flex flex-col justify-between p-4 z-20">
          <div className="space-y-1.5">
            <div className="px-2.5 pb-2 text-[9px] font-extrabold text-slate-400 uppercase tracking-widest border-b border-gov-border mb-3">
              Platform Consoles
            </div>
            <nav className="space-y-1">
              {menuItems.map((item) => {
                const Icon = item.icon;
                const isActive = location.pathname === item.path;
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={`flex items-center space-x-2.5 px-3 py-2 rounded-lg text-xs font-bold transition-all duration-150 ${
                      isActive 
                        ? 'bg-gov-navy text-white shadow-sm' 
                        : 'text-slate-600 hover:bg-gov-bg hover:text-gov-navy'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.name}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          {/* Footer branding */}
          <div className="p-2.5 bg-gov-bg rounded-xl border border-gov-border text-[9px] text-slate-500 leading-relaxed">
            🛡️ **Restricted System**  
            Internal SCRB portal. Access and audit logs monitored under KSP Security Directive.
          </div>
        </aside>

        {/* Dynamic page content container */}
        <main className="flex-1 overflow-hidden relative flex flex-col">
          {children}
        </main>
      </div>
    </div>
  );
}
