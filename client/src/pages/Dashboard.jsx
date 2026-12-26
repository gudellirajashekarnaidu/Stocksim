import React, { useEffect, useState, useContext } from 'react';
import { Link } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import IndicesBar from '../components/IndicesBar';
import LoadingSpinner from '../components/LoadingSpinner';
import Toast from '../components/Toast';

const Dashboard = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatMoney, formatNative } = useContext(CurrencyContext);
  const [netWorth, setNetWorth] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [advancing, setAdvancing] = useState(false);
  const [toast, setToast] = useState(null);

  const loadData = async () => {
    const [nwRes, historyRes] = await Promise.allSettled([
      api.get('/trade/net-worth'),
      api.get('/trade/history'),
    ]);
    if (nwRes.status === 'fulfilled') setNetWorth(nwRes.value.data);
    if (historyRes.status === 'fulfilled') setHistory((historyRes.value.data || []).slice(0, 6));
    setLoading(false);
  };

  useEffect(() => { loadData(); }, []);

  const handleAdvanceMonth = async () => {
    setAdvancing(true);
    try {
      const { data } = await api.post('/simulation/advance-month');
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadData();
    } catch {
      setToast({ message: 'Failed to simulate month', type: 'error' });
    }
    setAdvancing(false);
  };

  if (loading) return <LoadingSpinner text="Loading dashboard..." />;

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container">
        <IndicesBar symbols={['NIFTY50', 'SENSEX', 'BANKNIFTY', 'SPX']} />

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', marginBottom: '20px' }}>
          <div>
            <h1 className="page-title" style={{ marginBottom: '2px' }}>Welcome back, <span>{user?.name?.split(' ')[0]}</span></h1>
            <p className="page-subtitle">Your unified multi-asset command center</p>
          </div>
          <button className="btn btn-success btn-sm" onClick={handleAdvanceMonth} disabled={advancing}>
            {advancing ? 'Simulating...' : '⏩ Advance +1 Month'}
          </button>
        </div>

        <div className="dashboard-grid mb-6">
          <div className="gw-summary-card" style={{ marginBottom: 0 }}>
            <div className="text-gw-muted" style={{ fontSize: '0.74rem', fontWeight: 700 }}>CASH WALLET</div>
            <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.7rem', fontWeight: 800, color: '#38bdf8' }}>
              {formatMoney(user?.virtualBalance || 0, 'USD', { mask: true })}
            </div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0 }}>
            <div className="text-gw-muted" style={{ fontSize: '0.74rem', fontWeight: 700 }}>STOCKS &amp; MTF</div>
            <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.7rem', fontWeight: 800 }}>
              {formatMoney((netWorth?.stocksUsd || 0) + (netWorth?.mtfPositionsUsd || 0), 'USD', { mask: true })}
            </div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0 }}>
            <div className="text-gw-muted" style={{ fontSize: '0.74rem', fontWeight: 700 }}>MUTUAL FUNDS &amp; BONDS</div>
            <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.7rem', fontWeight: 800 }}>
              {formatMoney((netWorth?.mutualFundsUsd || 0) + (netWorth?.bondsUsd || 0), 'USD', { mask: true })}
            </div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0 }}>
            <div className="text-gw-muted" style={{ fontSize: '0.74rem', fontWeight: 700 }}>TRUE NET WORTH</div>
            <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.7rem', fontWeight: 800, color: '#00d09c' }}>
              {formatMoney(netWorth?.netWorthUsd || 0, 'USD', { mask: true })}
            </div>
          </div>
        </div>

        <div className="tools-row">
          <Link to="/market" className="tool-tile"><div className="tool-icon">📈</div><span className="tool-label">Stocks &amp; MTF</span></Link>
          <Link to="/fno" className="tool-tile"><div className="tool-icon">⚡</div><span className="tool-label">F&amp;O Chain</span></Link>
          <Link to="/mutual-funds" className="tool-tile"><div className="tool-icon">◔</div><span className="tool-label">Mutual Funds</span></Link>
          <Link to="/bonds" className="tool-tile"><div className="tool-icon">📜</div><span className="tool-label">Bonds</span></Link>
          <Link to="/ipos" className="tool-tile"><div className="tool-icon">📢</div><span className="tool-label">IPOs</span></Link>
          <Link to="/loans" className="tool-tile"><div className="tool-icon">🏦</div><span className="tool-label">Loans</span></Link>
        </div>

        <div className="gw-section-header">
          <h2 className="gw-section-title">Recent Trades</h2>
          <Link to="/portfolio" className="gw-link-btn">View Full Balance Sheet ›</Link>
        </div>

        {history.length === 0 ? (
          <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
            No trades yet. <Link to="/market" style={{ color: 'var(--gw-green)' }}>Start trading →</Link>
          </div>
        ) : (
          <div className="gw-list-box">
            {history.map(t => (
              <div key={t._id} className="gw-list-row" style={{ cursor: 'default' }}>
                <div>
                  <div style={{ fontWeight: 700 }}>{t.stockId?.symbol || '—'} · <span style={{ color: t.transactionType === 'BUY' ? 'var(--gw-green)' : 'var(--gw-red)' }}>{t.transactionType}</span></div>
                  <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>{t.orderStyle} · {t.quantity} shares @ {formatNative(t.pricePerShare, t.currency || 'USD')}</div>
                </div>
                <strong style={{ fontSize: '0.9rem' }}>{formatNative(t.totalAmount, t.currency || 'USD')}</strong>
              </div>
            ))}
          </div>
        )}
      </div>
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default Dashboard;
