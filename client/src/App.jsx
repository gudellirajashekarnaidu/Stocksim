import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { CurrencyProvider } from './context/CurrencyContext';
import Navbar from './components/Navbar';
import ServerVersionBanner from './components/ServerVersionBanner';
import ProtectedRoute from './components/ProtectedRoute';
import LiveTicker from './components/LiveTicker';
import Toast from './components/Toast';
import useLivePrices from './hooks/useLivePrices';

import Landing from './pages/Landing';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import StocksHub from './pages/StocksHub';
import FnoHub from './pages/FnoHub';
import MutualFundsHub from './pages/MutualFundsHub';
import LoansHub from './pages/LoansHub';
import BondsPage from './pages/BondsPage';
import IpoPage from './pages/IpoPage';
import StockDetails from './pages/StockDetails';
import Portfolio from './pages/Portfolio';
import AdminDashboard from './pages/AdminDashboard';
import Leaderboard from './pages/Leaderboard';

const GlobalAlerts = () => {
  const { notification } = useLivePrices();
  const [toast, setToast] = useState(null);

  useEffect(() => {
    if (notification) {
      setToast({
        message: notification.message,
        type: notification.type === 'ORDER_FILLED' ? 'success' : 'info'
      });
    }
  }, [notification?.timestamp]);

  if (!toast) return null;
  return <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />;
};

const App = () => {
  return (
    <AuthProvider>
      <CurrencyProvider>
        <Router>
          <Navbar />
          <ServerVersionBanner />
          <LiveTicker />
          <GlobalAlerts />
          <Routes>
            {/* Public */}
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/market" element={<StocksHub />} />
            <Route path="/stocks" element={<StocksHub />} />
            <Route path="/fno" element={<FnoHub />} />
            <Route path="/mutual-funds" element={<MutualFundsHub />} />
            <Route path="/loans" element={<LoansHub />} />
            <Route path="/bonds" element={<BondsPage />} />
            <Route path="/ipos" element={<IpoPage />} />
            <Route path="/stock/:id" element={<StockDetails />} />
            <Route path="/leaderboard" element={<Leaderboard />} />

            {/* Protected */}
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/portfolio" element={<Portfolio />} />
            </Route>

            {/* Admin */}
            <Route element={<ProtectedRoute adminRequired={true} />}>
              <Route path="/admin" element={<AdminDashboard />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </CurrencyProvider>
    </AuthProvider>
  );
};

export default App;
