import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import IndicesBar from '../components/IndicesBar';
import LoadingSpinner from '../components/LoadingSpinner';
import Toast from '../components/Toast';
import useLivePrices from '../hooks/useLivePrices';

const FnoHub = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatInr, formatMoney } = useContext(CurrencyContext);
  const { indices: liveIndices } = useLivePrices();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [tab, setTab] = useState('explore');
  const [segment, setSegment] = useState('EQUITY'); // EQUITY | COMMODITIES
  const [instruments, setInstruments] = useState({ equity: [], commodities: [], expiries: [] });
  const [chainData, setChainData] = useState(null);
  const [selectedSymbol, setSelectedSymbol] = useState(searchParams.get('symbol') || '');
  const [selectedExpiry, setSelectedExpiry] = useState('');
  const [showGreeks, setShowGreeks] = useState(false);

  const [positions, setPositions] = useState({ positions: [], totalMtmUsd: 0 });
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [chainLoading, setChainLoading] = useState(false);
  const [orderTicket, setOrderTicket] = useState(null); // { symbol, instrumentType, side, strike, price, expiry, lotSize }
  const [lots, setLots] = useState(1);
  const [submitting, setSubmitting] = useState(false);
  const [toast, setToast] = useState(null);

  const loadInstruments = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get('/fno/instruments');
      setInstruments(data);
    } catch {}
    setLoading(false);
  }, []);

  const loadOptionChain = useCallback(async (sym, exp = '') => {
    if (!sym) return;
    setChainLoading(true);
    try {
      const url = exp ? `/fno/option-chain/${sym}?expiry=${exp}` : `/fno/option-chain/${sym}`;
      const { data } = await api.get(url);
      setChainData(data);
      setSelectedExpiry(data.expiry);
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Failed to load option chain', type: 'error' });
    }
    setChainLoading(false);
  }, []);

  const loadPositionsAndOrders = useCallback(async () => {
    if (!user) return;
    const [pRes, oRes] = await Promise.allSettled([api.get('/fno/positions'), api.get('/fno/orders')]);
    if (pRes.status === 'fulfilled') setPositions(pRes.value.data);
    if (oRes.status === 'fulfilled') setOrders(oRes.value.data || []);
  }, [user]);

  useEffect(() => { loadInstruments(); }, [loadInstruments]);
  useEffect(() => { if (selectedSymbol) loadOptionChain(selectedSymbol, selectedExpiry); }, [selectedSymbol]);
  useEffect(() => { if (tab === 'positions' || tab === 'orders') loadPositionsAndOrders(); }, [tab, loadPositionsAndOrders]);

  const activeList = (segment === 'EQUITY' ? instruments.equity : instruments.commodities).map(inst => {
    const live = liveIndices[inst.symbol];
    return live ? { ...inst, price: live.price, change: live.change, pctChange: live.pctChange } : inst;
  });

  const handleOpenChain = (sym) => {
    setSelectedSymbol(sym);
    setSelectedExpiry('');
    loadOptionChain(sym, '');
  };

  const handleTradeSubmit = async () => {
    if (!user) { navigate('/login'); return; }
    setSubmitting(true);
    try {
      const { data } = await api.post('/fno/trade', {
        symbol: orderTicket.symbol,
        instrumentType: orderTicket.instrumentType,
        side: orderTicket.side,
        expiry: orderTicket.expiry,
        strike: orderTicket.strike || 0,
        lots,
      });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setOrderTicket(null);
      setLots(1);
      loadPositionsAndOrders();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'F&O order failed', type: 'error' });
    }
    setSubmitting(false);
  };

  const handleSquareOff = async (posId) => {
    try {
      const { data } = await api.post(`/fno/positions/${posId}/square-off`);
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadPositionsAndOrders();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Square-off failed', type: 'error' });
    }
  };

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container">
        <IndicesBar symbols={['NIFTY50', 'SENSEX']} />

        <div className="hub-tabs">
          {[
            ['explore', 'Explore'],
            ['positions', `Positions${positions.openCount ? ` (${positions.openCount})` : ''}`],
            ['orders', 'Orders'],
            ['watchlists', 'All watchlists'],
          ].map(([k, lbl]) => (
            <button key={k} className={`hub-tab${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{lbl}</button>
          ))}
        </div>

        {/* =================== EXPLORE TAB =================== */}
        {tab === 'explore' && (
          <>
            <div className="gw-section-header" style={{ marginTop: 0 }}>
              <div className="gw-section-title">Top traded</div>
            </div>

            <div className="chip-row" style={{ marginBottom: '14px' }}>
              <button className={`filter-chip${segment === 'EQUITY' ? ' active' : ''}`} onClick={() => setSegment('EQUITY')}>Equity</button>
              <button className={`filter-chip${segment === 'COMMODITIES' ? ' active' : ''}`} onClick={() => setSegment('COMMODITIES')}>Commodities</button>
            </div>

            {loading ? <LoadingSpinner text="Loading F&O contracts..." /> : (
              <div className="gw-list-box" style={{ marginBottom: '26px' }}>
                {activeList.map(inst => {
                  const gain = (inst.change ?? 0) >= 0;
                  return (
                    <div key={inst.symbol} className="gw-list-row" onClick={() => handleOpenChain(inst.symbol)}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <div className="gw-avatar" style={{
                          background: inst.category === 'COMMODITY' ? '#f59e0b' : (inst.category === 'INDEX' ? '#5367ff' : '#00d09c'),
                          borderRadius: '50%'
                        }}>
                          {inst.symbol.slice(0, 2)}
                        </div>
                        <div>
                          <div style={{ fontWeight: 700, fontSize: '0.96rem' }}>{inst.name}</div>
                          <div style={{ display: 'flex', gap: '10px', fontSize: '0.8rem', marginTop: '2px' }}>
                            <span style={{ color: '#fff', fontWeight: 600 }}>
                              {Number(inst.price).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </span>
                            <span style={{ color: gain ? 'var(--gw-green)' : 'var(--gw-red)', fontWeight: 700 }}>
                              {gain ? '+' : ''}{Number(inst.change || 0).toFixed(2)} ({Number(inst.pctChange || 0).toFixed(2)}%)
                            </span>
                            <span className="text-gw-muted">Lot: {inst.lotSize}</span>
                          </div>
                        </div>
                      </div>
                      <button
                        className="notif-btn"
                        style={{ borderRadius: '50%', width: '40px', height: '40px', justifyContent: 'center' }}
                        onClick={(e) => { e.stopPropagation(); handleOpenChain(inst.symbol); }}
                        title="Open Option Chain"
                      >
                        ⛓
                      </button>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Live Black-Scholes Option Chain Viewer */}
            {chainLoading && <LoadingSpinner text="Computing live Black-Scholes Option Chain & Greeks..." />}
            {chainData && !chainLoading && (
              <div className="gw-summary-card" style={{ padding: '18px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', marginBottom: '14px' }}>
                  <div>
                    <h2 style={{ fontSize: '1.15rem', marginBottom: '2px' }}>
                      {chainData.name} · Option Chain
                    </h2>
                    <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', display: 'flex', gap: '14px', flexWrap: 'wrap' }}>
                      <span>Spot: <strong style={{ color: '#fff' }}>{chainData.spotPrice.toLocaleString('en-IN')}</strong></span>
                      <span>Futures: <strong style={{ color: '#00d09c' }}>{chainData.futuresPrice.toLocaleString('en-IN')}</strong></span>
                      <span>PCR: <strong style={{ color: chainData.pcr >= 1 ? '#00d09c' : '#eb5b3c' }}>{chainData.pcr}</strong></span>
                      <span>Max Pain: <strong style={{ color: '#fff' }}>{chainData.maxPain}</strong></span>
                      <span>Lot: <strong>{chainData.lotSize}</strong></span>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                    {chainData.expiries.map(exp => (
                      <button key={exp} className={`filter-chip${selectedExpiry === exp ? ' active' : ''}`} onClick={() => loadOptionChain(chainData.symbol, exp)}>
                        {exp}
                      </button>
                    ))}
                    <button className={`filter-chip${showGreeks ? ' active' : ''}`} onClick={() => setShowGreeks(g => !g)}>
                      Greeks
                    </button>
                    <button
                      className="btn btn-primary btn-sm"
                      onClick={() => setOrderTicket({
                        symbol: chainData.symbol, instrumentType: 'FUT', side: 'BUY',
                        strike: 0, price: chainData.futuresPrice, expiry: selectedExpiry, lotSize: chainData.lotSize
                      })}
                    >
                      Trade Futures
                    </button>
                  </div>
                </div>

                <div style={{ overflowX: 'auto' }}>
                  <table className="oc-table">
                    <thead>
                      <tr>
                        <th colSpan={showGreeks ? 5 : 4} style={{ color: '#00d09c' }}>CALLS (CE)</th>
                        <th className="oc-strike-cell">STRIKE</th>
                        <th colSpan={showGreeks ? 5 : 4} style={{ color: '#eb5b3c' }}>PUTS (PE)</th>
                      </tr>
                      <tr>
                        <th>OI</th>
                        {showGreeks && <th>Δ / IV</th>}
                        <th>LTP</th>
                        <th>Chg%</th>
                        <th>Action</th>
                        <th className="oc-strike-cell">Price</th>
                        <th>Action</th>
                        <th>Chg%</th>
                        <th>LTP</th>
                        {showGreeks && <th>Δ / IV</th>}
                        <th>OI</th>
                      </tr>
                    </thead>
                    <tbody>
                      {chainData.chain.map(row => (
                        <tr key={row.strike} className={row.isATM ? 'atm-row' : ''}>
                          <td className="text-gw-muted">{(row.ce.oi / 1000).toFixed(0)}K</td>
                          {showGreeks && <td className="text-gw-muted">{row.ce.delta} / {row.ce.iv}%</td>}
                          <td style={{ fontWeight: 700 }}>{row.ce.price.toFixed(2)}</td>
                          <td style={{ color: row.ce.changePct >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>{row.ce.changePct}%</td>
                          <td>
                            <div style={{ display: 'flex', gap: '4px', justifyContent: 'center' }}>
                              <button className="oc-buy-btn" onClick={() => setOrderTicket({ symbol: chainData.symbol, instrumentType: 'CE', side: 'BUY', strike: row.strike, price: row.ce.price, expiry: selectedExpiry, lotSize: chainData.lotSize })}>B</button>
                              <button className="oc-sell-btn" onClick={() => setOrderTicket({ symbol: chainData.symbol, instrumentType: 'CE', side: 'SELL', strike: row.strike, price: row.ce.price, expiry: selectedExpiry, lotSize: chainData.lotSize })}>S</button>
                            </div>
                          </td>
                          <td className="oc-strike-cell">{row.strike}{row.isATM ? ' •' : ''}</td>
                          <td>
                            <div style={{ display: 'flex', gap: '4px', justifyContent: 'center' }}>
                              <button className="oc-buy-btn" onClick={() => setOrderTicket({ symbol: chainData.symbol, instrumentType: 'PE', side: 'BUY', strike: row.strike, price: row.pe.price, expiry: selectedExpiry, lotSize: chainData.lotSize })}>B</button>
                              <button className="oc-sell-btn" onClick={() => setOrderTicket({ symbol: chainData.symbol, instrumentType: 'PE', side: 'SELL', strike: row.strike, price: row.pe.price, expiry: selectedExpiry, lotSize: chainData.lotSize })}>S</button>
                            </div>
                          </td>
                          <td style={{ color: row.pe.changePct >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>{row.pe.changePct}%</td>
                          <td style={{ fontWeight: 700 }}>{row.pe.price.toFixed(2)}</td>
                          {showGreeks && <td className="text-gw-muted">{row.pe.delta} / {row.pe.iv}%</td>}
                          <td className="text-gw-muted">{(row.pe.oi / 1000).toFixed(0)}K</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )}

        {/* =================== POSITIONS TAB =================== */}
        {tab === 'positions' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <button className="btn btn-success" onClick={() => navigate('/login')}>Login to view F&amp;O Positions</button>
            </div>
          ) : (
            <>
              <div className="gw-summary-card">
                <div className="text-gw-muted" style={{ fontSize: '0.78rem', fontWeight: 700 }}>LIVE F&amp;O MTM P&amp;L</div>
                <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2rem', fontWeight: 800, color: (positions.totalMtmUsd || 0) >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                  {formatMoney(positions.totalMtmUsd || 0, 'USD', { signed: true, mask: true })}
                </div>
              </div>
              {positions.positions.length === 0 ? (
                <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                  No F&amp;O positions yet. Open an Option Chain from Explore to place your first trade!
                </div>
              ) : (
                <div className="gw-list-box">
                  {positions.positions.map(p => {
                    const gain = (p.pnlNative || 0) >= 0;
                    return (
                      <div key={p._id} className="gw-list-row" style={{ cursor: 'default' }}>
                        <div>
                          <div style={{ fontWeight: 700 }}>
                            {p.contractLabel} <span style={{ fontSize: '0.7rem', color: p.side === 'BUY' ? 'var(--gw-green)' : 'var(--gw-red)' }}>({p.side})</span>
                          </div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                            {p.lots} lot ({p.quantity} qty) · Entry {p.entryPrice?.toFixed(2)} · LTP {p.currentPrice?.toFixed(2)} · Margin {formatInr(p.marginBlockedNative)}
                          </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <div style={{ textAlign: 'right' }}>
                            <div style={{ fontWeight: 800, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                              {formatInr(p.pnlNative || 0, { signed: true, decimals: 2 })}
                            </div>
                            <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>{p.status}</div>
                          </div>
                          {p.status === 'OPEN' && (
                            <button className="btn btn-danger btn-sm" onClick={() => handleSquareOff(p._id)}>Exit</button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )
        )}

        {/* =================== ORDERS TAB =================== */}
        {tab === 'orders' && (
          <div className="gw-list-box">
            {orders.length === 0 ? (
              <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>No F&amp;O orders yet.</div>
            ) : orders.map(o => (
              <div key={o._id} className="gw-list-row" style={{ cursor: 'default' }}>
                <div>
                  <div style={{ fontWeight: 700 }}>{o.contractLabel}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                    {o.side} · {o.lots} lot(s) ({o.quantity} qty) @ {o.price?.toFixed(2)}
                  </div>
                </div>
                <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--gw-green)' }}>{o.status}</span>
              </div>
            ))}
          </div>
        )}

        {tab === 'watchlists' && (
          <div className="gw-card-grid">
            {[...instruments.equity, ...instruments.commodities].map(i => (
              <div key={i.symbol} className="gw-card" onClick={() => { setTab('explore'); handleOpenChain(i.symbol); }}>
                <div style={{ fontWeight: 800 }}>{i.name}</div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{i.category} · Lot {i.lotSize}</div>
                <div style={{ fontWeight: 700, marginTop: '8px', fontSize: '1.05rem' }}>{formatInr(i.price, { decimals: 2 })}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* F&O Trade Modal */}
      {orderTicket && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setOrderTicket(null)}>
          <div className="modal-card" style={{ maxWidth: '420px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1rem' }}>
                {orderTicket.side} {orderTicket.symbol} {orderTicket.instrumentType === 'FUT' ? 'FUT' : `${orderTicket.strike} ${orderTicket.instrumentType}`}
              </h2>
              <button className="modal-close" onClick={() => setOrderTicket(null)}>✕</button>
            </div>
            <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '12px' }}>
              Expiry: {orderTicket.expiry} · Lot size: {orderTicket.lotSize} · Price: ₹{orderTicket.price.toFixed(2)}
            </div>
            <label className="form-label">Number of Lots</label>
            <div style={{ display: 'flex', gap: '8px', marginBottom: '14px' }}>
              <button className="btn btn-outline btn-sm" onClick={() => setLots(l => Math.max(1, l - 1))}>−</button>
              <input type="number" min="1" max="50" value={lots} onChange={e => setLots(Math.max(1, parseInt(e.target.value) || 1))} className="form-input" style={{ textAlign: 'center', fontWeight: 800 }} />
              <button className="btn btn-outline btn-sm" onClick={() => setLots(l => Math.min(50, l + 1))}>+</button>
            </div>
            <div style={{ background: '#191e26', borderRadius: '10px', padding: '12px', marginBottom: '14px', fontSize: '0.84rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                <span className="text-gw-muted">Total Quantity</span>
                <strong>{lots * orderTicket.lotSize}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                <span className="text-gw-muted">{orderTicket.instrumentType === 'FUT' || orderTicket.side === 'SELL' ? 'Est. Margin Blocked' : 'Premium Required'}</span>
                <strong style={{ color: '#00d09c' }}>
                  {formatInr(
                    orderTicket.instrumentType === 'FUT'
                      ? lots * orderTicket.lotSize * orderTicket.price * 0.18
                      : (orderTicket.side === 'SELL'
                        ? lots * orderTicket.lotSize * (chainData?.spotPrice || orderTicket.price) * 0.20
                        : lots * orderTicket.lotSize * orderTicket.price),
                    { decimals: 2 }
                  )}
                </strong>
              </div>
              {orderTicket.instrumentType !== 'FUT' && (() => {
                const qty = lots * orderTicket.lotSize;
                const prem = orderTicket.price;
                const isCall = orderTicket.instrumentType === 'CE';
                const isBuy = orderTicket.side === 'BUY';
                const breakeven = isCall ? orderTicket.strike + prem : orderTicket.strike - prem;
                return (
                  <div style={{ borderTop: '1px solid var(--gw-border)', paddingTop: '6px', marginTop: '6px', fontSize: '0.75rem', display: 'grid', gap: '3px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span className="text-gw-muted">Breakeven at Expiry</span>
                      <strong>{breakeven.toFixed(2)}</strong>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span className="text-gw-muted">Max Loss</span>
                      <strong style={{ color: 'var(--gw-red)' }}>{isBuy ? formatInr(qty * prem) : 'Unlimited (Risk Managed)'}</strong>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span className="text-gw-muted">Max Profit</span>
                      <strong style={{ color: 'var(--gw-green)' }}>{isBuy ? (isCall ? 'Unlimited' : formatInr(qty * (orderTicket.strike - prem))) : formatInr(qty * prem)}</strong>
                    </div>
                  </div>
                );
              })()}
            </div>
            <button
              className={`btn btn-full ${orderTicket.side === 'BUY' ? 'btn-success' : 'btn-danger'}`}
              disabled={submitting}
              onClick={handleTradeSubmit}
            >
              {submitting ? 'Placing order...' : `${orderTicket.side} ${lots} Lot(s)`}
            </button>
          </div>
        </div>
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default FnoHub;
