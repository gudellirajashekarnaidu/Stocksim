import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import StockChart from '../components/StockChart';
import LoadingSpinner from '../components/LoadingSpinner';
import TradeModal from '../components/TradeModal';
import OrderBook from '../components/OrderBook';
import AnalystRatings from '../components/AnalystRatings';
import PriceAlertModal from '../components/PriceAlertModal';
import Toast from '../components/Toast';
import useLivePrices from '../hooks/useLivePrices';

const StockDetails = () => {
  const { id } = useParams();
  const { user } = useContext(AuthContext);
  const { formatNative, formatMoney, trackStockView } = useContext(CurrencyContext);
  const { prices } = useLivePrices();

  const [stock, setStock] = useState(null);
  const [loading, setLoading] = useState(true);
  const [alerts, setAlerts] = useState([]);
  const [showModal, setShowModal] = useState(false);
  const [showAlertModal, setShowAlertModal] = useState(false);
  const [toast, setToast] = useState(null);
  const [watched, setWatched] = useState(false);
  const [watchLoading, setWatchLoading] = useState(false);
  const [priceFlash, setPriceFlash] = useState('');

  const loadAlerts = useCallback(() => {
    if (!user || !id) return;
    api.get('/alerts')
      .then(res => setAlerts((res.data || []).filter(a => a.stockId === id)))
      .catch(() => {});
  }, [user, id]);

  useEffect(() => {
    const fetchStock = async () => {
      setLoading(true);
      try {
        const { data } = await api.get(`/stocks/${id}`);
        setStock(data);
        trackStockView(data);
      } catch (err) {
        console.error('Failed to fetch stock:', err.message);
      } finally {
        setLoading(false);
      }
    };
    fetchStock();
  }, [id, trackStockView]);

  useEffect(() => {
    if (!user || !id) return;
    api.get(`/market/watchlist/${id}/status`)
      .then(res => setWatched(res.data.watched))
      .catch(() => {});
    loadAlerts();
  }, [user, id, loadAlerts]);

  const currency = stock?.currency || 'USD';
  const liveData = prices[id];
  const displayPrice = liveData ? liveData.currentPrice : stock?.currentPrice;
  const displayChange = liveData ? liveData.priceChange : (stock?.currentPrice - (stock?.previousPrice || stock?.currentPrice));
  const displayPct = liveData ? liveData.percentageChange : (stock?.previousPrice > 0 ? ((stock?.currentPrice - stock?.previousPrice) / stock?.previousPrice * 100) : 0);

  useEffect(() => {
    if (!liveData) return;
    setPriceFlash(liveData.priceChange >= 0 ? 'flash-green' : 'flash-red');
    const t = setTimeout(() => setPriceFlash(''), 1000);
    return () => clearTimeout(t);
  }, [liveData?.currentPrice]);

  const handleToggleWatch = async () => {
    if (!user) return;
    setWatchLoading(true);
    try {
      const { data } = await api.post(`/market/watchlist/${id}`);
      setWatched(data.watched);
      setToast({ message: data.message, type: 'success' });
    } catch {
      setToast({ message: 'Failed to update watchlist', type: 'error' });
    } finally {
      setWatchLoading(false);
    }
  };

  const handleDeleteAlert = async (alertId) => {
    try {
      await api.delete(`/alerts/${alertId}`);
      loadAlerts();
    } catch {}
  };

  if (loading) return <LoadingSpinner text="Loading real-time stock data..." />;

  if (!stock) return (
    <div className="page-wrapper">
      <div className="container">
        <div className="card empty-state">
          <div className="empty-state-icon">❌</div>
          <p>Stock not found.</p>
          <Link to="/market" className="btn btn-primary" style={{ marginTop: '16px' }}>← Back to Market</Link>
        </div>
      </div>
    </div>
  );

  const isGain = displayChange >= 0;

  return (
    <div className="page-wrapper">
      <div className="container">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
          <Link to="/market" className="btn btn-outline btn-sm">← Back to Stocks</Link>
          {user && (
            <div style={{ display: 'flex', gap: '8px' }}>
              <button className="btn btn-outline btn-sm" onClick={() => setShowAlertModal(true)} style={{ borderColor: 'rgba(245,158,11,0.4)', color: '#f59e0b' }}>
                🔔 Set Price Alert
              </button>
              <button onClick={handleToggleWatch} disabled={watchLoading} className="btn btn-outline btn-sm" style={{
                background: watched ? 'rgba(245,158,11,0.12)' : 'transparent',
                borderColor: watched ? 'rgba(245,158,11,0.4)' : 'var(--border)',
                color: watched ? '#f59e0b' : 'var(--text-muted)'
              }}>
                {watched ? '★ In Watchlist' : '☆ Add to Watchlist'}
              </button>
            </div>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 340px', gap: '24px', alignItems: 'flex-start', marginBottom: '28px' }}>
          <div>
            <div style={{ marginBottom: '20px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px', flexWrap: 'wrap' }}>
                <span className="stock-symbol" style={{ fontSize: '0.95rem', padding: '6px 14px' }}>{stock.symbol}</span>
                {stock.sector && <span className="stock-sector">{stock.sector}</span>}
                <span className="stock-sector" style={{ color: '#00d09c' }}>{stock.market === 'IN' ? 'NSE / BSE' : 'NASDAQ / NYSE'}</span>
                {stock.mtfEligible && <span className="stock-sector" style={{ color: '#a5b4fc' }}>{stock.mtfLeverage || 4}x MTF</span>}
              </div>
              <h1 style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.8rem', fontWeight: '800', marginBottom: '4px' }}>
                {stock.companyName}
              </h1>

              <div style={{ display: 'flex', alignItems: 'baseline', gap: '14px', flexWrap: 'wrap', marginTop: '6px' }}>
                <div className={`stock-live-price ${priceFlash}`} style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2.6rem', fontWeight: '800', color: '#fff', lineHeight: 1 }}>
                  {formatNative(displayPrice, currency)}
                </div>
                <span className={`badge ${isGain ? 'badge-gain' : 'badge-loss'}`} style={{ fontSize: '0.9rem', padding: '6px 12px' }}>
                  {isGain ? '▲' : '▼'} {formatNative(Math.abs(displayChange ?? 0), currency)} ({Math.abs(displayPct ?? 0).toFixed(2)}%)
                </span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Prev Close: {formatNative(stock.previousPrice, currency)}
                </span>
              </div>
            </div>

            <div className="chart-container" style={{ marginBottom: '24px' }}>
              <div className="chart-header">
                <span className="chart-title">📈 Advanced Technical Chart</span>
                <span style={{ fontSize: '0.78rem', color: 'var(--gw-green)' }}>● Live Ticks</span>
              </div>
              <StockChart historyData={stock.historicalPrices} candles={stock.candles || []} symbol={stock.symbol} analytics={stock.analytics} />
            </div>

            {stock.analytics && <AnalystRatings analytics={stock.analytics} currentPrice={displayPrice} />}

            <div className="gw-summary-card">
              <h3 style={{ fontSize: '0.88rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-secondary)', marginBottom: '12px' }}>
                Key Financial Fundamentals
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px' }}>
                {[
                  ['Market Cap', stock.marketCap || 'N/A'],
                  ['P/E Ratio', stock.peRatio ? stock.peRatio.toFixed(1) : 'N/A'],
                  ['Div. Yield', stock.dividendYield ? `${stock.dividendYield}%` : '0.00%'],
                  ['Day Range', `${formatNative(stock.dailyLow || 0, currency)} – ${formatNative(stock.dailyHigh || 0, currency)}`],
                  ['52W Range', `${formatNative(stock.weekLow52 || 0, currency)} – ${formatNative(stock.weekHigh52 || 0, currency)}`],
                  ['Volume', stock.volume ? `${(stock.volume / 1000000).toFixed(1)}M` : 'N/A'],
                  ['Avg Volume', stock.avgVolume ? `${(stock.avgVolume / 1000000).toFixed(1)}M` : 'N/A'],
                  ['Exchange', stock.market === 'IN' ? 'NSE / BSE' : 'NASDAQ / NYSE'],
                  ['Currency', currency === 'INR' ? 'INR (₹)' : 'USD ($)']
                ].map(([label, val]) => (
                  <div key={label} style={{ background: '#191e26', border: '1px solid var(--gw-border)', borderRadius: '8px', padding: '10px 12px' }}>
                    <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '3px' }}>{label}</div>
                    <div style={{ fontSize: '0.9rem', fontWeight: '700', color: '#fff' }}>{val}</div>
                  </div>
                ))}
              </div>
            </div>

            {stock.description && (
              <div className="gw-summary-card">
                <h3 style={{ fontSize: '0.88rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-secondary)', marginBottom: '8px' }}>
                  About {stock.companyName}
                </h3>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.88rem', lineHeight: '1.7' }}>{stock.description}</p>
              </div>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
            <div className="gw-summary-card" style={{ marginBottom: 0 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <h3 style={{ fontWeight: 700, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>⚡ TRADE DESK</h3>
                <span style={{ fontSize: '0.72rem', color: 'var(--gw-green)' }}>CNC · MIS · MTF</span>
              </div>
              {user ? (
                <>
                  <div style={{ background: '#191e26', borderRadius: '8px', padding: '10px', marginBottom: '12px', textAlign: 'center' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Available Cash</div>
                    <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.35rem', fontWeight: 700, color: 'var(--gw-green)' }}>
                      {formatMoney(user.virtualBalance, 'USD', { mask: true })}
                    </div>
                  </div>
                  <div style={{ background: '#191e26', borderRadius: '8px', padding: '10px', marginBottom: '14px', textAlign: 'center' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Live Price</div>
                    <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.65rem', fontWeight: 800, color: '#fff' }}>
                      {formatNative(displayPrice, currency)}
                    </div>
                  </div>
                  <button id="open-trade-modal" className="btn btn-success btn-full" style={{ padding: '13px', fontSize: '0.98rem' }} onClick={() => setShowModal(true)}>
                    ⚡ Trade {stock.symbol}
                  </button>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '10px' }}>
                    <span>Market · Limit · Stop Loss</span>
                    <span>Up to {stock.mtfLeverage || 4}x</span>
                  </div>
                </>
              ) : (
                <Link to="/login" className="btn btn-success btn-full">Login to Trade</Link>
              )}
            </div>

            <OrderBook stockId={stock._id} currentPrice={displayPrice} currency={currency} />

            {alerts.length > 0 && (
              <div className="gw-summary-card" style={{ marginBottom: 0, padding: '14px' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: '8px' }}>Active Alerts ({alerts.length})</div>
                {alerts.map(a => (
                  <div key={a._id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.78rem', padding: '6px 0', borderBottom: '1px solid var(--gw-border)' }}>
                    <span>{a.condition} {formatNative(a.targetPrice, currency)} {a.triggered ? '✅' : '⏳'}</span>
                    <button className="gw-link-btn" style={{ color: 'var(--gw-red)' }} onClick={() => handleDeleteAlert(a._id)}>✕</button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {showModal && (
        <TradeModal stock={{ ...stock, currentPrice: displayPrice }} onClose={() => setShowModal(false)} onSuccess={(d) => setToast({ message: d.message, type: 'success' })} />
      )}
      {showAlertModal && (
        <PriceAlertModal stock={{ ...stock, currentPrice: displayPrice }} onClose={() => setShowAlertModal(false)} onCreated={(d) => { setToast({ message: d.message, type: 'success' }); loadAlerts(); }} />
      )}
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default StockDetails;
