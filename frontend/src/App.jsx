import React, { createContext, useContext, useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import axios from 'axios';

import Login from './pages/Login';
import OTPLogin from './pages/OTPLogin';
import Dashboard from './pages/Dashboard';
import MapDashboard from './pages/MapDashboard';
import Cases from './pages/Cases';
import CaseDetail from './pages/CaseDetail';
import NetworkGraph from './pages/NetworkGraph';
import Syndicates from './pages/Syndicates';
import SyndicateDetail from './pages/SyndicateDetail';
import PredictiveMap from './pages/PredictiveMap';
import AnomalyQueue from './pages/AnomalyQueue';
import Governance from './pages/Governance';
import OfficerProfile from './pages/OfficerProfile';
import ChatbotWidget from './pages/ChatbotWidget';
import GovernmentLayout from './components/GovernmentLayout';

// Single axios instance — uses relative URLs so all requests go through the Vite proxy.
// Never hardcode http://localhost:8000 here; that bypasses the proxy and breaks cookies.
const axiosInstance = axios.create({
  withCredentials: true, // required for HttpOnly refresh-token cookie
});

// Create Auth Context
const AuthContext = createContext(null);

export const useAuth = () => useContext(AuthContext);

export default function App() {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pendingSession, setPendingSession] = useState(null); // stores { token, email, phone, username }

  // Silent authentication check on boot
  useEffect(() => {
    const checkAuth = async () => {
      try {
        // Attempt token refresh
        const res = await axiosInstance.post('/auth/refresh');
        const token = res.data.access_token;
        setAccessToken(token);
        
        // Fetch current user details using access token
        const userRes = await axiosInstance.get('/auth/me', {
          headers: { Authorization: `Bearer ${token}` }
        });
        setUser(userRes.data);
      } catch (err) {
        // Silent re-auth failed (no active session or expired cookie)
        setUser(null);
        setAccessToken(null);
      } finally {
        setLoading(false);
      }
    };
    checkAuth();
  }, []);

  const loginWithToken = async (token) => {
    setAccessToken(token);
    try {
      const userRes = await axiosInstance.get('/auth/me', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUser(userRes.data);
      setPendingSession(null);
    } catch (err) {
      console.error("Failed to fetch user after MFA success", err);
      logout();
    }
  };

  const logout = async () => {
    try {
      await axiosInstance.post('/auth/logout');
    } catch (err) {
      console.error("Logout request failed", err);
    } finally {
      setUser(null);
      setAccessToken(null);
      setPendingSession(null);
    }
  };

  // Protected route wrapper
  const ProtectedRoute = ({ children }) => {
    if (loading) {
      return (
        <div className="flex h-screen w-screen flex-col items-center justify-center bg-[#F4F6F8] text-[#2D3748]">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-slate-350 border-t-blue-600"></div>
          <p className="mt-4 font-serif font-bold text-slate-700">Verifying secure session...</p>
        </div>
      );
    }
    return user ? children : <Navigate to="/login" replace />;
  };

  // Government Shared Layout Route wrapper
  const GovernmentRoute = ({ children }) => {
    return (
      <ProtectedRoute>
        <GovernmentLayout>{children}</GovernmentLayout>
      </ProtectedRoute>
    );
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        loading,
        pendingSession,
        setPendingSession,
        loginWithToken,
        logout
      }}
    >
      <BrowserRouter>
        <Routes>
          <Route
            path="/login"
            element={user ? <Navigate to="/dashboard" replace /> : <Login />}
          />
          <Route
            path="/login/otp"
            element={user ? <Navigate to="/dashboard" replace /> : <OTPLogin />}
          />
          <Route
            path="/dashboard"
            element={
              <GovernmentRoute>
                <Dashboard />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/map"
            element={
              <GovernmentRoute>
                <MapDashboard />
              </GovernmentRoute>
            }
          />
          <Route
            path="/cases"
            element={
              <GovernmentRoute>
                <Cases />
              </GovernmentRoute>
            }
          />
          <Route
            path="/fir/:firId"
            element={
              <GovernmentRoute>
                <CaseDetail />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/network"
            element={
              <GovernmentRoute>
                <NetworkGraph />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/syndicates"
            element={
              <GovernmentRoute>
                <Syndicates />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/syndicate/:id"
            element={
              <GovernmentRoute>
                <SyndicateDetail />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/predictive"
            element={
              <GovernmentRoute>
                <PredictiveMap />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/anomaly-queue"
            element={
              <GovernmentRoute>
                <AnomalyQueue />
              </GovernmentRoute>
            }
          />
          <Route
            path="/dashboard/governance"
            element={
              <GovernmentRoute>
                <Governance />
              </GovernmentRoute>
            }
          />
          <Route
            path="/officer/:id"
            element={
              <GovernmentRoute>
                <OfficerProfile />
              </GovernmentRoute>
            }
          />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
        <ChatbotWidget />
      </BrowserRouter>
    </AuthContext.Provider>
  );
}
