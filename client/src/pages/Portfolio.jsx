import React, { useEffect, useState, useContext } from 'react';
import { Link } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import LoadingSpinner from '../components/LoadingSpinner';
import PortfolioChart from '../components/PortfolioChart';
import TradeModal from '../components/TradeModal';
import ActiveOrders from '../components/ActiveOrders';
import Toast from '../components/Toast';
import useLivePrices from '../hooks/useLivePrices';

const Portfolio = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatMoney, formatNative, USD_INR } = useContext(CurrencyContext);
  const { prices } = useLivePrices();

  const [portfolio, setPortfolio] = useState(null);
  const [netWorth, setNetWorth] = useState(null);
  const [history, setHistory] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [activeTab, setActiveTab] = useState('holdings');
  const [loading, setLoading] = useState(true);
  const [selectedStock, setSelectedStock] = useState(null);
  const [toast, setToast] = useState(null);
  const [histFilter, setHistFilter] = useState('ALL');
  const [resetting, setResetting] = useState(false);
  const [advancing, setAdvancing] = useState(false);

  const fetchData = async () => {
    const [portRes, nwRes, histRes, alertRes] = await Promise.allSettled([
      api.get('/trade/portfolio'),
      api.get('/trade/net-worth'),
      api.get('/trade/history'),
      api.get('/alerts'),
    ]);
    if (portRes.status === 'fulfilled') setPortfolio(portRes.value.data);
    if (nwRes.status === 'fulfilled') setNetWorth(nwRes.value.data);
    if (histRes.status === 'fulfilled') setHistory(histRes.value.data || []);
    if (alertRes.status === 'fulfilled') setAlerts(alertRes.value.data || []);
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleResetAccount = async () => {
    if (!window.confirm('Reset your entire account (Stocks, MTF, F&O, Mutual Funds, SIPs, Bonds, IPOs, Loans) back to $100,000 virtual cash?')) return;
    setResetting(true);
    try {
      const { data } = await api.post('/auth/reset-balance');
      updateBalanceLocally(data.virtualBalance);
      setToast({ message: data.message, type: 'success' });
      await fetchData();
    } catch {
      setToast({ message: 'Failed to reset account', type: 'error' });
    } finally {
      setResetting(false);
    }
  };

  const handleAdvanceMonth = async () => {
    setAdvancing(true);
    try {
      const { data } = await api.post('/simulation/advance-month');
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      await fetchData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Simulation failed', type: 'error' });
    } finally {
      setAdvancing(false);
    }
  };

  const handleExportCsv = () => {
    const header = 'Date,Symbol,Type,Style,Product,Currency,Quantity,Price,TotalAmount,ChargesUSD,Status\n';
    const rows = history.map(t => [
      new Date(t.createdAt).toISOString(),
      t.stockId?.symbol || '',
      t.transactionType,
      t.orderStyle,
      t.productType || 'CNC',
      t.currency || 'USD',
      t.quantity,
      t.pricePerShare,
      t.totalAmount,
      t.chargesUsd || 0,
      t.status,
    ].join(',')).join('\n');
    const blob = new Blob([header + rows], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'stocksim_trade_ledger.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDeleteAlert = async (alertId) => {
    await api.delete(`/alerts/${alertId}`);
    fetchData();
  };

  if (loading) return <LoadingSpinner text="Loading unified balance sheet..." />;

  const toUsd = (amt, cur) => (cur === 'INR' ? amt / USD_INR : amt);

  // Correctly convert INR holdings to USD base when applying live ticks!
  const liveHoldings = (portfolio?.holdings || []).map(h => {
    const currency = h.currency || 'USD';
    const live = prices[h.stockId];
    if (live) {
      const nativeCost = h.quantity * h.averageBuyPrice;
      const nativeVal = h.quantity * live.currentPrice;
      return {
        ...h,
        currentPrice: live.currentPrice,
        currentValueNative: nativeVal,
        currentValue: toUsd(nativeVal, currency),
        profitLoss: toUsd(nativeVal - nativeCost, currency),
        profitLossPercentage: nativeCost > 0 ? (((nativeVal - nativeCost) / nativeCost) * 100).toFixed(2) : '0.00',
      };
    }
    return h;
  });

  const investedUsd = liveHoldings.reduce((s, h) => s + toUsd(h.quantity * h.averageBuyPrice, h.currency || 'USD'), 0);
  const holdingsUsd = liveHoldings.reduce((s, h) => s + (h.currentValue ?? 0), 0);
  const totalPlUsd = holdingsUsd - investedUsd;
  const totalPlPct = investedUsd > 0 ? ((totalPlUsd / investedUsd) * 100).toFixed(2) : '0.00';

  const filteredHistory = histFilter === 'ALL' ? history : history.filter(t => t.transactionType === histFilter);

  return (
    <div className="page-wrapper">
      <div className="container">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px', marginBottom: '22px' }}>
          <div>
            <h1 className="page-title" style={{ marginBottom: '4px' }}>My <span>Portfolio &amp; Net Worth</span></h1>
            <p className="page-subtitle">Unified balance sheet across Stocks, MTF, F&amp;O, Mutual Funds, Bonds, IPOs &amp; Loans</p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <button className="btn btn-success btn-sm" onClick={handleAdvanceMonth} disabled={advancing}>
              {advancing ? 'Simulating...' : '⏩ Advance +1 Month (SIPs/Coupons/EMI)'}
            </button>
            <button className="btn btn-outline btn-sm" onClick={handleExportCsv}>⬇ Export CSV</button>
            <button className="btn btn-ghost btn-sm" onClick={handleResetAccount} disabled={resetting}>
              {resetting ? 'Resetting...' : '🔄 Reset All'}
            </button>
          </div>
        </div>

        {/* True Cross-Asset Balance Sheet */}
        {netWorth && (
          <div className="gw-summary-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px', marginBottom: '16px' }}>
              <div>
                <div className="text-gw-muted" style={{ fontSize: '0.76rem', fontWeight: 700 }}>TRUE NET WORTH (ASSETS − LOANS)</div>
                <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2.2rem', fontWeight: 800, color: '#00d09c' }}>
                  {formatMoney(netWorth.netWorthUsd, 'USD', { mask: true })}
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>TOTAL FEES &amp; TAXES PAID</div>
                <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.25rem', fontWeight: 700 }}>{formatMoney(netWorth.totalChargesUsd, 'USD')}</div>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))', gap: '10px' }}>
              {[
                ['Cash Wallet', netWorth.cashUsd, '#38bdf8'],
                [`Stocks & ETFs (${netWorth.counts.stocks})`, netWorth.stocksUsd, '#00d09c'],
                [`MTF / MIS (${netWorth.counts.mtfPositions})`, netWorth.mtfPositionsUsd, '#a5b4fc'],
                [`F&O Margin (${netWorth.counts.fnoPositions})`, netWorth.fnoMarginUsd, '#f59e0b'],
                [`Mutual Funds (${netWorth.counts.mutualFunds})`, netWorth.mutualFundsUsd, '#34d399'],
                [`Bonds (${netWorth.counts.bonds})`, netWorth.bondsUsd, '#60a5fa'],
                [`IPO Blocked (${netWorth.counts.ipoBlocked})`, netWorth.ipoBlockedUsd, '#c084fc'],
                [`Loans Liability (${netWorth.counts.activeLoans})`, -netWorth.loansLiabilityUsd, '#eb5b3c'],
              ].map(([label, val, col]) => (
                <div key={label} style={{ background: '#191e26', border: '1px solid var(--gw-border)', borderRadius: '10px', padding: '10px 12px' }}>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '3px' }}>{label}</div>
                  <div style={{ fontWeight: 800, color: col }}>{formatMoney(val, 'USD', { mask: true })}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Equity Analytics */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', marginBottom: '22px' }}>
          <div className="gw-summary-card" style={{ marginBottom: 0, padding: '14px 16px' }}>
            <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>EQUITY P&amp;L</div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, color: totalPlUsd >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>
              {formatMoney(totalPlUsd, 'USD', { signed: true, mask: true })} ({totalPlPct}%)
            </div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0, padding: '14px 16px' }}>
            <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>SHARPE RATIO</div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, color: '#38bdf8' }}>{portfolio?.sharpeRatio || '0.00'}</div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0, padding: '14px 16px' }}>
            <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>WIN RATE</div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--gw-green)' }}>{portfolio?.winRate || '0.0'}%</div>
          </div>
          <div className="gw-summary-card" style={{ marginBottom: 0, padding: '14px 16px' }}>
            <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>EST. MAX DRAWDOWN</div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--gw-red)' }}>{portfolio?.maxDrawdown || '0.0'}%</div>
          </div>
        </div>

        {liveHoldings.length > 0 && (
          <div className="gw-summary-card" style={{ display: 'flex', justifyContent: 'center', maxHeight: '280px' }}>
            <PortfolioChart holdings={liveHoldings} />
          </div>
        )}

        {/* Sub-Tabs */}
        <div className="hub-tabs">
          {[
            ['holdings', `Holdings (${liveHoldings.length})`],
            ['orders', 'Active Orders'],
            ['alerts', `Price Alerts (${alerts.length})`],
            ['history', `Trade Ledger (${history.length})`],
          ].map(([k, lbl]) => (
            <button key={k} className={`hub-tab${activeTab === k ? ' active' : ''}`} onClick={() => setActiveTab(k)}>{lbl}</button>
          ))}
        </div>

        {activeTab === 'holdings' && (
          liveHoldings.length === 0 ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <p className="text-gw-muted" style={{ marginBottom: '14px' }}>No stock holdings yet.</p>
              <Link to="/market" className="btn btn-success">Explore Stocks →</Link>
            </div>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr><th>Symbol</th><th>Market</th><th>Qty</th><th>Avg Cost</th><th>LTP</th><th>Value</th><th>P&amp;L</th><th></th></tr>
                </thead>
                <tbody>
                  {liveHoldings.map(h => {
                    const isGain = h.profitLoss >= 0;
                    const cur = h.currency || 'USD';
                    return (
                      <tr key={h.stockId}>
                        <td><span className="stock-symbol">{h.symbol}</span></td>
                        <td style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{h.market || 'US'} ({cur})</td>
                        <td style={{ fontWeight: 700 }}>{h.quantity}</td>
                        <td>{formatNative(h.averageBuyPrice, cur)}</td>
                        <td className="td-primary">{formatNative(h.currentPrice, cur)}</td>
                        <td>{formatMoney(h.currentValue, 'USD', { mask: true })}</td>
                        <td style={{ color: isGain ? 'var(--gw-green)' : 'var(--gw-red)', fontWeight: 700 }}>
                          {formatMoney(h.profitLoss, 'USD', { signed: true, mask: true })} ({h.profitLossPercentage}%)
                        </td>
                        <td>
                          <button className="btn btn-outline btn-sm" onClick={() => setSelectedStock({
                            _id: h.stockId, symbol: h.symbol, companyName: h.companyName,
                            currentPrice: h.currentPrice, currency: cur, market: h.market || 'US', mtfEligible: true, mtfLeverage: 4
                          })}>Trade</button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        )}

        {activeTab === 'orders' && <ActiveOrders onOrderCancelled={fetchData} />}

        {activeTab === 'alerts' && (
          alerts.length === 0 ? (
            <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
              No price alerts yet. Open any stock chart to create one.
            </div>
          ) : (
            <div className="gw-list-box">
              {alerts.map(a => (
                <div key={a._id} className="gw-list-row" style={{ cursor: 'default' }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{a.symbol} · {a.condition} {formatNative(a.targetPrice, a.currency || 'USD')}</div>
                    <div className="text-gw-muted" style={{ fontSize: '0.75rem' }}>{a.triggered ? '✅ Triggered' : '⏳ Active'}</div>
                  </div>
                  <button className="btn btn-ghost btn-sm" onClick={() => handleDeleteAlert(a._id)}>Delete</button>
                </div>
              ))}
            </div>
          )
        )}

        {activeTab === 'history' && (
          <>
            <div className="chip-row" style={{ marginBottom: '12px' }}>
              {['ALL', 'BUY', 'SELL'].map(f => (
                <button key={f} className={`filter-chip${histFilter === f ? ' active' : ''}`} onClick={() => setHistFilter(f)}>{f}</button>
              ))}
            </div>
            {filteredHistory.length === 0 ? (
              <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>No transactions found.</div>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr><th>Time</th><th>Symbol</th><th>Type</th><th>Mode</th><th>Qty</th><th>Price</th><th>Total</th><th>Fees</th></tr>
                  </thead>
                  <tbody>
                    {filteredHistory.map(t => (
                      <tr key={t._id}>
                        <td className="text-xs text-muted-custom">{new Date(t.createdAt).toLocaleString()}</td>
                        <td><span className="stock-symbol">{t.stockId?.symbol || '—'}</span></td>
                        <td><span className={`badge ${t.transactionType === 'BUY' ? 'badge-gain' : 'badge-loss'}`}>{t.transactionType}</span></td>
                        <td style={{ fontSize: '0.78rem' }}>{t.orderStyle}</td>
                        <td>{t.quantity}</td>
                        <td>{formatNative(t.pricePerShare, t.currency || 'USD')}</td>
                        <td className="td-primary">{formatNative(t.totalAmount, t.currency || 'USD')}</td>
                        <td style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>{formatMoney(t.chargesUsd || 0, 'USD')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>

      {selectedStock && (
        <TradeModal stock={selectedStock} onClose={() => { setSelectedStock(null); fetchData(); }}
          onSuccess={(data) => { setToast({ message: data.message, type: 'success' }); fetchData(); setSelectedStock(null); }} />
      )}
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default Portfolio;
