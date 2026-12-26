import React, { useEffect, useState, useCallback, useContext } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import IndicesBar from '../components/IndicesBar';
import TradeModal from '../components/TradeModal';
import ActiveOrders from '../components/ActiveOrders';
import LoadingSpinner from '../components/LoadingSpinner';
import Toast from '../components/Toast';
import useLivePrices from '../hooks/useLivePrices';

const LOGO_COLORS = ['#2563eb', '#00d09c', '#eb5b3c', '#8b5cf6', '#f59e0b', '#06b6d4', '#ec4899'];
const pickColor = (sym = '') => LOGO_COLORS[sym.charCodeAt(0) % LOGO_COLORS.length];

const StocksHub = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatNative, formatMoney, recentStocks, trackStockView } = useContext(CurrencyContext);
  const { prices, newsEvents, connected } = useLivePrices();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [tab, setTab] = useState(searchParams.get('tab') || 'explore');
  const [stocks, setStocks] = useState([]);
  const [bonds, setBonds] = useState([]);
  const [sectors, setSectors] = useState([]);
  const [portfolio, setPortfolio] = useState(null);
  const [positions, setPositions] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [search, setSearch] = useState('');
  const [marketFilter, setMarketFilter] = useState(''); // '' | 'IN' | 'US' | 'ETF' | 'MTF'
  const [sector, setSector] = useState('');
  const [sort, setSort] = useState('');

  const [selectedStock, setSelectedStock] = useState(null);
  const [defaultProduct, setDefaultProduct] = useState('CNC');
  const [toast, setToast] = useState(null);

  const loadExplore = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ limit: '120' });
      if (search) params.append('search', search);
      if (sector) params.append('sector', sector);
      if (sort) params.append('sort', sort);
      if (marketFilter === 'IN' || marketFilter === 'US') params.append('market', marketFilter);
      if (marketFilter === 'ETF') params.append('assetType', 'ETF');
      if (marketFilter === 'MTF') params.append('mtfOnly', 'true');
      if (marketFilter === 'FNO') params.append('fnoOnly', 'true');

      const [stRes, secRes, bondRes] = await Promise.allSettled([
        api.get(`/stocks?${params}`),
        api.get('/market/sectors'),
        api.get('/bonds'),
      ]);
      if (stRes.status === 'fulfilled') setStocks(stRes.value.data.stocks || []);
      if (secRes.status === 'fulfilled') setSectors(secRes.value.data || []);
      if (bondRes.status === 'fulfilled') setBonds(bondRes.value.data || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [search, sector, sort, marketFilter]);

  const loadUserData = useCallback(async () => {
    if (!user) return;
    const [portRes, posRes, histRes] = await Promise.allSettled([
      api.get('/trade/portfolio'),
      api.get('/trade/positions'),
      api.get('/trade/history'),
    ]);
    if (portRes.status === 'fulfilled') setPortfolio(portRes.value.data);
    if (posRes.status === 'fulfilled') setPositions(posRes.value.data.positions || []);
    if (histRes.status === 'fulfilled') setHistory(histRes.value.data || []);
  }, [user]);

  useEffect(() => {
    const t = setTimeout(loadExplore, 200);
    return () => clearTimeout(t);
  }, [loadExplore]);

  useEffect(() => {
    if (tab !== 'explore') loadUserData();
  }, [tab, loadUserData]);

  const liveStocks = stocks.map(s => {
    const live = prices[s._id];
    return live ? { ...s, currentPrice: live.currentPrice, priceChange: live.priceChange, percentageChange: live.percentageChange } : s;
  });

  const mostTraded = liveStocks.filter(s => s.mostTraded).slice(0, 4);
  const mtfStocks = liveStocks.filter(s => s.mtfEligible && s.market === 'IN').slice(0, 4);
  const displayRecent = recentStocks.length > 0 ? recentStocks : liveStocks.filter(s => ['RVNL', 'RPOWER', 'SUZLON', 'SBIFUNDS', 'ADANIPORTS'].includes(s.symbol));

  const openTrade = (stock, product = 'CNC') => {
    if (!user) { navigate('/login'); return; }
    trackStockView(stock);
    setDefaultProduct(product);
    setSelectedStock(stock);
  };

  const handleSquareOff = async (posId) => {
    try {
      const { data } = await api.post(`/trade/positions/${posId}/square-off`);
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadUserData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Square-off failed', type: 'error' });
    }
  };

  const openPositionsCount = positions.filter(p => p.status === 'OPEN').length;

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container">
        {/* Top Live Indices Bar */}
        <IndicesBar symbols={['NIFTY50', 'SENSEX', 'BANKNIFTY', 'SPX']} />

        {/* Breaking News Banner */}
        {newsEvents.length > 0 && (
          <div style={{
            background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)',
            borderRadius: '10px', padding: '9px 14px', marginBottom: '16px', display: 'flex', gap: '10px', alignItems: 'center'
          }}>
            <span style={{ fontSize: '0.75rem', fontWeight: 800, color: '#f59e0b' }}>NEWS</span>
            <span style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              <strong style={{ color: '#fff' }}>{newsEvents[0].symbol}</strong>: {newsEvents[0].headline}
            </span>
          </div>
        )}

        {/* Groww Stocks Sub-Tabs */}
        <div className="hub-tabs">
          {[
            ['explore', 'Explore'],
            ['holdings', 'Holdings'],
            ['positions', `Positions${openPositionsCount ? ` (${openPositionsCount})` : ''}`],
            ['orders', 'Orders'],
          ].map(([key, label]) => (
            <button key={key} className={`hub-tab${tab === key ? ' active' : ''}`} onClick={() => setTab(key)}>
              {label}
            </button>
          ))}
        </div>

        {/* =================== EXPLORE TAB =================== */}
        {tab === 'explore' && (
          <>
            {/* Recently Viewed Strip */}
            {displayRecent.length > 0 && (
              <>
                <div className="gw-section-header" style={{ marginTop: 0 }}>
                  <div className="gw-section-title">Recently viewed</div>
                  <span style={{ fontSize: '0.75rem', color: connected ? 'var(--gw-green)' : 'var(--gw-red)', fontWeight: 700 }}>
                    ● {connected ? 'LIVE' : 'SYNCING'}
                  </span>
                </div>
                <div className="recent-strip">
                  {displayRecent.slice(0, 7).map(s => {
                    const pct = Number(s.percentageChange ?? 0);
                    const gain = pct >= 0;
                    return (
                      <Link
                        key={s._id}
                        to={`/stock/${s._id}`}
                        onClick={() => trackStockView(s)}
                        className="recent-chip"
                      >
                        <div className="gw-avatar" style={{ background: pickColor(s.symbol) }}>
                          {s.symbol.slice(0, 3)}
                        </div>
                        <div style={{ fontSize: '0.78rem', fontWeight: 700, marginTop: '4px' }}>
                          {s.symbol.length > 8 ? `${s.symbol.slice(0, 7)}...` : s.symbol}
                        </div>
                        <div style={{ fontSize: '0.76rem', fontWeight: 700, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                          {gain ? '+' : ''}{pct.toFixed(2)}%
                        </div>
                      </Link>
                    );
                  })}
                </div>
              </>
            )}

            {/* Products & Tools Grid */}
            <div className="gw-section-header">
              <div className="gw-section-title">Products and tools</div>
            </div>
            <div className="tools-row">
              <button className="tool-tile" onClick={() => setMarketFilter(marketFilter === 'MTF' ? '' : 'MTF')}>
                <div className="tool-icon">⚡</div>
                <span className="tool-label">MTF (4x)</span>
              </button>
              <button className="tool-tile" onClick={() => setMarketFilter(marketFilter === 'ETF' ? '' : 'ETF')}>
                <div className="tool-icon">📊</div>
                <span className="tool-label">ETF</span>
              </button>
              <button className="tool-tile" onClick={() => setMarketFilter(marketFilter === 'US' ? '' : 'US')}>
                <div className="tool-icon">💲</div>
                <span className="tool-label">US Stocks</span>
              </button>
              <Link className="tool-tile" to="/ipos">
                <span className="tool-badge">4</span>
                <div className="tool-icon">📢</div>
                <span className="tool-label">IPO</span>
              </Link>
              <Link className="tool-tile" to="/bonds">
                <div className="tool-icon">📜</div>
                <span className="tool-label">Bonds</span>
              </Link>
              <Link className="tool-tile" to="/fno">
                <div className="tool-icon">🎯</div>
                <span className="tool-label">Option Chain</span>
              </Link>
            </div>

            {/* Popular Bonds */}
            {bonds.length > 0 && !search && !marketFilter && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">🛡️ Popular Bonds</div>
                  <Link to="/bonds" className="gw-link-btn">See all ›</Link>
                </div>
                <div className="gw-card-grid">
                  {bonds.slice(0, 4).map(b => (
                    <div key={b.code} className="gw-card" onClick={() => navigate('/bonds')}>
                      <div className="gw-avatar" style={{ background: b.logoColor, marginBottom: '12px' }}>{b.logoText}</div>
                      <div style={{ fontWeight: 700, fontSize: '0.92rem', marginBottom: '12px', minHeight: '42px' }}>{b.name}</div>
                      <div style={{ fontFamily: 'Outfit,sans-serif', fontWeight: 800, fontSize: '1.2rem', color: '#fff' }}>
                        {b.yieldPct.toFixed(2)}%
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '6px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                        <span>{b.tenureMonths} months</span>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '5px', fontWeight: 700, color: '#fff' }}>
                          {b.rating} <span style={{ width: '7px', height: '7px', borderRadius: '50%', background: 'var(--gw-green)' }} />
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* Most Traded Grid */}
            {mostTraded.length > 0 && !search && !marketFilter && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">Most traded on StockSim</div>
                </div>
                <div className="gw-card-grid">
                  {mostTraded.map(s => {
                    const chg = s.priceChange ?? (s.currentPrice - s.previousPrice);
                    const pct = s.percentageChange ?? 0;
                    const gain = chg >= 0;
                    return (
                      <div key={s._id} className="gw-card" onClick={() => openTrade(s, 'CNC')}>
                        <div className="gw-avatar" style={{ background: pickColor(s.symbol), marginBottom: '12px' }}>
                          {s.symbol.slice(0, 3)}
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.92rem', marginBottom: '10px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                          {s.companyName}
                        </div>
                        <div style={{ fontFamily: 'Outfit,sans-serif', fontWeight: 800, fontSize: '1.1rem' }}>
                          {formatNative(s.currentPrice, s.currency || 'USD')}
                        </div>
                        <div style={{ fontSize: '0.8rem', fontWeight: 700, color: gain ? 'var(--gw-green)' : 'var(--gw-red)', marginTop: '3px' }}>
                          {gain ? '+' : ''}{chg.toFixed(2)} ({pct.toFixed(2)}%)
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )}

            {/* Most Traded in MTF */}
            {mtfStocks.length > 0 && !search && !marketFilter && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">Most traded in MTF (Up to 4x Leverage)</div>
                </div>
                <div className="gw-card-grid">
                  {mtfStocks.map(s => {
                    const pct = s.percentageChange ?? 0;
                    const gain = pct >= 0;
                    return (
                      <div key={s._id} className="gw-card" onClick={() => openTrade(s, 'MTF')}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                          <div className="gw-avatar" style={{ background: pickColor(s.symbol) }}>{s.symbol.slice(0, 3)}</div>
                          <span style={{ fontSize: '0.7rem', fontWeight: 800, background: 'rgba(83,103,255,0.2)', color: '#a5b4fc', padding: '3px 8px', borderRadius: '6px' }}>
                            {s.mtfLeverage || 4}x MTF
                          </span>
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{s.symbol}</div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: '6px' }}>
                          <span style={{ fontWeight: 800 }}>{formatNative(s.currentPrice, s.currency || 'INR')}</span>
                          <span style={{ fontSize: '0.78rem', fontWeight: 700, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                            {gain ? '+' : ''}{pct.toFixed(2)}%
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )}

            {/* Full Directory */}
            <div className="gw-section-header">
              <div className="gw-section-title">All Stocks &amp; ETFs ({liveStocks.length})</div>
            </div>

            <div className="chip-row" style={{ marginBottom: '12px' }}>
              {[
                ['', 'All'],
                ['IN', '🇮🇳 India Stocks'],
                ['US', '🇺🇸 US Stocks'],
                ['ETF', 'ETFs'],
                ['MTF', 'MTF Eligible'],
                ['FNO', 'F&O Stocks'],
              ].map(([val, label]) => (
                <button key={val} className={`filter-chip${marketFilter === val ? ' active' : ''}`} onClick={() => setMarketFilter(val)}>
                  {label}
                </button>
              ))}
            </div>

            <div className="search-bar-row" style={{ marginBottom: '16px' }}>
              <input className="form-input" placeholder="Search symbol or company..." value={search} onChange={e => setSearch(e.target.value)} />
              <select className="form-select" value={sort} onChange={e => setSort(e.target.value)}>
                <option value="">Sort: Default</option>
                <option value="gainers">Top Gainers</option>
                <option value="losers">Top Losers</option>
                <option value="dividend">High Dividend</option>
                <option value="pe_low">Low P/E Value</option>
                <option value="volume">Most Volume</option>
                <option value="price_asc">Price: Low → High</option>
                <option value="price_desc">Price: High → Low</option>
              </select>
              <select className="form-select" value={sector} onChange={e => setSector(e.target.value)}>
                <option value="">All Sectors</option>
                {sectors.map(sec => <option key={sec.sector} value={sec.sector}>{sec.sector}</option>)}
              </select>
            </div>

            {loading ? (
              <LoadingSpinner text="Loading live equities..." />
            ) : (
              <div className="stock-grid">
                {liveStocks.map(stock => {
                  const pct = Number(stock.percentageChange ?? 0);
                  const gain = pct >= 0;
                  return (
                    <div key={stock._id} className="gw-card" style={{ cursor: 'default' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <div className="gw-avatar" style={{ background: pickColor(stock.symbol), width: '32px', height: '32px', fontSize: '0.68rem' }}>
                            {stock.symbol.slice(0, 3)}
                          </div>
                          <div>
                            <div style={{ fontWeight: 800, fontSize: '0.9rem' }}>{stock.symbol}</div>
                            <div style={{ fontSize: '0.68rem', color: 'var(--text-secondary)' }}>
                              {stock.market || 'US'} · {stock.assetType || 'STOCK'}
                            </div>
                          </div>
                        </div>
                        {stock.mtfEligible && (
                          <span style={{ fontSize: '0.65rem', fontWeight: 700, color: '#93c5fd', background: 'rgba(59,130,246,0.14)', padding: '2px 6px', borderRadius: '5px' }}>
                            {stock.mtfLeverage || 4}x
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '10px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {stock.companyName}
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '12px' }}>
                        <span style={{ fontFamily: 'Outfit,sans-serif', fontWeight: 800, fontSize: '1.1rem' }}>
                          {formatNative(stock.currentPrice, stock.currency || 'USD')}
                        </span>
                        <span style={{ fontSize: '0.82rem', fontWeight: 700, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                          {gain ? '▲ +' : '▼ '}{Math.abs(pct).toFixed(2)}%
                        </span>
                      </div>
                      <div style={{ display: 'flex', gap: '8px' }}>
                        <Link to={`/stock/${stock._id}`} onClick={() => trackStockView(stock)} className="btn btn-outline btn-sm" style={{ flex: 1 }}>
                          Chart
                        </Link>
                        <button className="btn btn-success btn-sm" style={{ flex: 1 }} onClick={() => openTrade(stock, 'CNC')}>
                          Trade
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}

        {/* =================== HOLDINGS TAB =================== */}
        {tab === 'holdings' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <p className="text-gw-muted" style={{ marginBottom: '14px' }}>Sign in to view your equity holdings and P&amp;L.</p>
              <Link to="/login" className="btn btn-success">Login</Link>
            </div>
          ) : (
            <>
              <div className="gw-summary-card">
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', fontWeight: 700 }}>
                  HOLDINGS ({portfolio?.holdings?.length || 0})
                </div>
                <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2rem', fontWeight: 800, marginTop: '4px' }}>
                  {formatMoney(portfolio?.currentValue || 0, 'USD', { mask: true })}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '12px', marginTop: '14px', borderTop: '1px solid var(--gw-border)', paddingTop: '12px' }}>
                  <div>
                    <div className="text-gw-muted" style={{ fontSize: '0.75rem' }}>Invested</div>
                    <strong>{formatMoney(portfolio?.investedAmount || 0, 'USD', { mask: true })}</strong>
                  </div>
                  <div>
                    <div className="text-gw-muted" style={{ fontSize: '0.75rem' }}>Total Returns</div>
                    <strong className={(portfolio?.totalProfitLoss || 0) >= 0 ? 'text-gw-green' : 'text-gw-red'}>
                      {formatMoney(portfolio?.totalProfitLoss || 0, 'USD', { mask: true, signed: true })} ({portfolio?.profitLossPercentage || '0.00'}%)
                    </strong>
                  </div>
                  <div>
                    <div className="text-gw-muted" style={{ fontSize: '0.75rem' }}>Cash Available</div>
                    <strong>{formatMoney(portfolio?.cashBalance || 0, 'USD', { mask: true })}</strong>
                  </div>
                </div>
              </div>

              {(portfolio?.holdings || []).length === 0 ? (
                <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                  No stock holdings yet. Explore and buy your first share!
                </div>
              ) : (
                <div className="gw-list-box">
                  {portfolio.holdings.map(h => {
                    const gain = h.profitLoss >= 0;
                    return (
                      <div key={h.stockId} className="gw-list-row" onClick={() => navigate(`/stock/${h.stockId}`)}>
                        <div>
                          <div style={{ fontWeight: 700 }}>{h.symbol} <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>· {h.quantity} qty</span></div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>Avg {formatNative(h.averageBuyPrice, h.currency || 'USD')}</div>
                        </div>
                        <div style={{ textAlign: 'right' }}>
                          <div style={{ fontWeight: 700 }}>{formatMoney(h.currentValue, 'USD', { mask: true })}</div>
                          <div style={{ fontSize: '0.78rem', fontWeight: 700, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                            {formatMoney(h.profitLoss, 'USD', { signed: true, mask: true })} ({h.profitLossPercentage}%)
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )
        )}

        {/* =================== POSITIONS TAB (MIS / MTF) =================== */}
        {tab === 'positions' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <Link to="/login" className="btn btn-success">Login to view positions</Link>
            </div>
          ) : positions.length === 0 ? (
            <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
              No Intraday (MIS) or MTF leveraged positions yet. Buy any stock using MIS (5x) or MTF (4x)!
            </div>
          ) : (
            <div className="gw-list-box">
              {positions.map(p => {
                const gain = (p.pnlUsd || 0) >= 0;
                return (
                  <div key={p._id} className="gw-list-row" style={{ cursor: 'default' }}>
                    <div>
                      <div style={{ fontWeight: 700 }}>
                        {p.symbol} <span style={{ fontSize: '0.7rem', padding: '2px 6px', borderRadius: '4px', background: 'rgba(83,103,255,0.18)', color: '#a5b4fc' }}>{p.productType} {p.leverage}x</span>
                      </div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                        {p.quantity} qty · Entry {formatNative(p.entryPrice, p.currency)} · LTP {formatNative(p.currentPrice, p.currency)}
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontWeight: 800, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                          {formatMoney(p.pnlUsd || 0, 'USD', { signed: true })}
                        </div>
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>{p.status}</div>
                      </div>
                      {p.status === 'OPEN' && (
                        <button className="btn btn-danger btn-sm" onClick={() => handleSquareOff(p._id)}>Square Off</button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )
        )}

        {/* =================== ORDERS TAB =================== */}
        {tab === 'orders' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <Link to="/login" className="btn btn-success">Login to view orders</Link>
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '20px' }}>
              <ActiveOrders onOrderCancelled={loadUserData} />
              <div className="gw-summary-card">
                <h3 style={{ marginBottom: '12px', fontSize: '1rem' }}>Executed Trade History</h3>
                {history.length === 0 ? (
                  <p className="text-gw-muted" style={{ fontSize: '0.86rem' }}>No executed orders yet.</p>
                ) : (
                  <div className="gw-list-box">
                    {history.slice(0, 20).map(tx => (
                      <div key={tx._id} className="gw-list-row" style={{ cursor: 'default' }}>
                        <div>
                          <div style={{ fontWeight: 700 }}>{tx.stockId?.symbol || '—'} · <span style={{ color: tx.transactionType === 'BUY' ? 'var(--gw-green)' : 'var(--gw-red)' }}>{tx.transactionType}</span></div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                            {tx.orderStyle} · {tx.quantity} shares @ {tx.pricePerShare?.toFixed(2)}
                          </div>
                        </div>
                        <div style={{ textAlign: 'right', fontSize: '0.82rem' }}>
                          <strong>{tx.totalAmount?.toFixed(2)}</strong>
                          <div style={{ fontSize: '0.7rem', color: 'var(--gw-green)' }}>{tx.status}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )
        )}
      </div>

      {selectedStock && (
        <TradeModal
          stock={selectedStock}
          defaultProduct={defaultProduct}
          onClose={() => setSelectedStock(null)}
          onSuccess={(data) => {
            setToast({ message: data.message, type: 'success' });
            setSelectedStock(null);
            loadUserData();
          }}
        />
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default StocksHub;
