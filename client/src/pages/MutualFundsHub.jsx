import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Line } from 'react-chartjs-2';
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler, Legend } from 'chart.js';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import LoadingSpinner from '../components/LoadingSpinner';
import Toast from '../components/Toast';
import useLivePrices from '../hooks/useLivePrices';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler, Legend);

const RETURN_FRAMES = [
  ['y3', '3Y Returns', '3Y'],
  ['y1', '1Y Returns', '1Y'],
  ['m6', '6M Returns', '6M'],
  ['d1', '1D Returns', '1D'],
];

const COLLECTIONS = [
  ['high_return', 'High return', '💰'],
  ['best_sip', 'Best SIP funds', '📅'],
  ['silver_funds', 'Silver Funds', '🥈'],
  ['5_star', '5 Star Funds', '🏢'],
  ['mid_cap', 'Mid Cap', '📈'],
  ['small_cap', 'Small Cap', '🏪'],
];

const MutualFundsHub = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatInr, hideBalances, toggleHideBalances, recentFunds, trackFundView } = useContext(CurrencyContext);
  const { mfNavs } = useLivePrices();
  const navigate = useNavigate();

  const [tab, setTab] = useState('explore');
  const [funds, setFunds] = useState([]);
  const [nfos, setNfos] = useState([]);
  const [holdingsData, setHoldingsData] = useState({ holdings: [], count: 0, investedInr: 0, currentValueInr: 0, totalReturnsInr: 0, totalReturnsPct: 0, dayReturnsInr: 0, dayReturnsPct: 0, xirr: 0 });
  const [sipsData, setSipsData] = useState({ monthlyTotalInr: 0, active: [], paused: [], cancelled: [] });
  const [cart, setCart] = useState({ items: [], count: 0, totalInr: 0 });
  const [watchlist, setWatchlist] = useState([]);

  // Filters & display toggles
  const [search, setSearch] = useState('');
  const [categoryChip, setCategoryChip] = useState('');
  const [collectionChip, setCollectionChip] = useState('');
  const [sortBy, setSortBy] = useState('y3');
  const [frameIdx, setFrameIdx] = useState(0);
  const [showReturnsPct, setShowReturnsPct] = useState(true);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState(null);

  // Modals
  const [selectedFund, setSelectedFund] = useState(null);
  const [investMode, setInvestMode] = useState('SIP');
  const [investAmount, setInvestAmount] = useState('2000');
  const [sipDueDay, setSipDueDay] = useState('5');
  const [showNfoModal, setShowNfoModal] = useState(false);
  const [showCartModal, setShowCartModal] = useState(false);
  const [showCalcModal, setShowCalcModal] = useState(false);
  const [showCompareModal, setShowCompareModal] = useState(false);
  const [showEditWatchModal, setShowEditWatchModal] = useState(false);
  const [editSip, setEditSip] = useState(null);
  const [editSipAmt, setEditSipAmt] = useState('');
  const [editSipStepUp, setEditSipStepUp] = useState('10');
  const [compareCodes, setCompareCodes] = useState(['INV-MIDCAP', 'BANDHAN-SMALL']);
  const [compareResult, setCompareResult] = useState([]);

  // SIP Calculator state
  const [calcInput, setCalcInput] = useState({ monthlyInr: 5000, annualReturnPct: 14, years: 10, stepUpPct: 10 });
  const [calcResult, setCalcResult] = useState(null);

  const [retFrameKey, retFrameLabel, retFrameShort] = RETURN_FRAMES[frameIdx];

  const loadExplore = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams({ sortBy });
    if (search) params.append('search', search);
    if (categoryChip) params.append('category', categoryChip);
    if (collectionChip) params.append('collection', collectionChip);
    const [fRes, nRes] = await Promise.allSettled([api.get(`/mf?${params}`), api.get('/mf/nfos')]);
    if (fRes.status === 'fulfilled') setFunds(fRes.value.data.funds || []);
    if (nRes.status === 'fulfilled') setNfos(nRes.value.data || []);
    setLoading(false);
  }, [search, categoryChip, collectionChip, sortBy]);

  const loadUserMfData = useCallback(async () => {
    if (!user) return;
    const [hRes, sRes, cRes, wRes] = await Promise.allSettled([
      api.get('/mf/holdings'),
      api.get('/mf/sips'),
      api.get('/mf/cart'),
      api.get('/mf/watchlist'),
    ]);
    if (hRes.status === 'fulfilled') setHoldingsData(hRes.value.data);
    if (sRes.status === 'fulfilled') setSipsData(sRes.value.data);
    if (cRes.status === 'fulfilled') setCart(cRes.value.data);
    if (wRes.status === 'fulfilled') setWatchlist(wRes.value.data || []);
  }, [user]);

  useEffect(() => {
    const t = setTimeout(loadExplore, 180);
    return () => clearTimeout(t);
  }, [loadExplore]);

  useEffect(() => {
    loadUserMfData();
  }, [loadUserMfData, tab]);

  // Merge live NAV ticks
  const liveFunds = funds.map(f => {
    const live = mfNavs[f.code];
    return live ? { ...f, nav: live.nav, returns: { ...f.returns, d1: live.d1 } } : f;
  });

  const openFundDetail = async (code) => {
    try {
      const { data } = await api.get(`/mf/${code}`);
      trackFundView(data);
      setSelectedFund(data);
      setInvestAmount(String(data.minSip || 500));
    } catch {}
  };

  const handleInvest = async (addToCartOnly = false) => {
    if (!user) { navigate('/login'); return; }
    const amt = parseFloat(investAmount);
    if (!amt || amt <= 0) return;
    try {
      if (addToCartOnly) {
        const { data } = await api.post('/mf/cart', {
          fundCode: selectedFund.code,
          investmentType: investMode,
          amountInr: amt,
          dueDay: parseInt(sipDueDay) || 5,
        });
        setToast({ message: data.message, type: 'success' });
        loadUserMfData();
        return;
      }
      const { data } = await api.post('/mf/invest', {
        fundCode: selectedFund.code,
        investmentType: investMode,
        amountInr: amt,
        dueDay: parseInt(sipDueDay) || 5,
      });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setSelectedFund(null);
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Investment failed', type: 'error' });
    }
  };

  const handleImportExternal = async () => {
    if (!user) { navigate('/login'); return; }
    try {
      const { data } = await api.post('/mf/import-external');
      setToast({ message: data.message, type: 'success' });
      loadUserMfData();
      setTab('dashboard');
    } catch {
      setToast({ message: 'Failed to import external funds', type: 'error' });
    }
  };

  const handleSipAction = async (sipId, action) => {
    try {
      const { data } = await api.post(`/mf/sips/${sipId}/${action}`);
      if (data.balance !== undefined) updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'SIP action failed', type: 'error' });
    }
  };

  const handleSaveSipEdit = async () => {
    if (!editSip) return;
    try {
      const { data } = await api.post(`/mf/sips/${editSip._id}/step-up`, {
        amountInr: parseFloat(editSipAmt) || editSip.amountInr,
        stepUpPct: parseFloat(editSipStepUp) || 0,
      });
      setToast({ message: data.message, type: 'success' });
      setEditSip(null);
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Failed to update SIP', type: 'error' });
    }
  };

  const handleRedeem = async (fundCode) => {
    try {
      const { data } = await api.post('/mf/redeem', { fundCode, redeemAll: true });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Redemption failed', type: 'error' });
    }
  };

  const handleCheckoutCart = async () => {
    try {
      const { data } = await api.post('/mf/cart/checkout');
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setShowCartModal(false);
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Checkout failed', type: 'error' });
    }
  };

  const handleRemoveCartItem = async (id) => {
    await api.delete(`/mf/cart/${id}`);
    loadUserMfData();
  };

  const handleToggleWatch = async (code) => {
    if (!user) { navigate('/login'); return; }
    const { data } = await api.post(`/mf/watchlist/${code}`);
    setToast({ message: data.watched ? 'Added to MF Watchlist' : 'Removed from MF Watchlist', type: 'info' });
    loadUserMfData();
  };

  const handleSubscribeNfo = async (nfo) => {
    if (!user) { navigate('/login'); return; }
    try {
      const { data } = await api.post('/mf/nfos/subscribe', { nfoCode: nfo.code, amountInr: nfo.minInvest || 1000 });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadUserMfData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'NFO subscription failed', type: 'error' });
    }
  };

  const runSipCalc = useCallback(async (input) => {
    try {
      const { data } = await api.post('/mf/sip-calculator', input);
      setCalcResult(data);
    } catch {}
  }, []);

  useEffect(() => {
    if (showCalcModal) runSipCalc(calcInput);
  }, [showCalcModal, calcInput, runSipCalc]);

  useEffect(() => {
    if (showCompareModal && compareCodes.length > 0) {
      api.get(`/mf/compare?codes=${compareCodes.join(',')}`).then(r => setCompareResult(r.data || []));
    }
  }, [showCompareModal, compareCodes]);

  const popularFunds = liveFunds.filter(f => f.popular).slice(0, 4);
  const beatingFunds = liveFunds.filter(f => f.beatingBenchmark).slice(0, 3);
  const risingFunds = liveFunds.filter(f => f.rising).slice(0, 4);
  const cycleFrame = () => setFrameIdx(i => (i + 1) % RETURN_FRAMES.length);

  return (
    <div className="page-wrapper" style={{ paddingTop: '16px' }}>
      <div className="container">
        <div className="gw-section-header" style={{ marginTop: 0, marginBottom: '6px' }}>
          <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Mutual Funds</h1>
          <button className="notif-btn" onClick={() => setShowCartModal(true)}>
            🛒 Cart {cart.count > 0 && <span className="notif-dot">{cart.count}</span>}
          </button>
        </div>

        {/* Sub-Tabs */}
        <div className="hub-tabs">
          {[
            ['explore', 'Explore'],
            ['dashboard', 'Dashboard'],
            ['sips', 'SIPs'],
            ['watchlist', 'Watchlist'],
          ].map(([k, lbl]) => (
            <button key={k} className={`hub-tab${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{lbl}</button>
          ))}
        </div>

        {/* =================== EXPLORE TAB =================== */}
        {tab === 'explore' && (
          <>
            {/* Recently viewed */}
            {recentFunds.length > 0 && (
              <>
                <div className="gw-section-header" style={{ marginTop: 0 }}>
                  <div className="gw-section-title">Recently viewed</div>
                </div>
                <div className="recent-strip">
                  {recentFunds.map(rf => (
                    <div key={rf.code} className="gw-card" style={{ minWidth: '240px', display: 'flex', alignItems: 'center', gap: '12px', padding: '12px' }} onClick={() => openFundDetail(rf.code)}>
                      <div className="gw-avatar" style={{ background: rf.logoColor || '#1d4ed8' }}>{rf.logoText || 'MF'}</div>
                      <div style={{ fontSize: '0.86rem', fontWeight: 700 }}>{rf.shortName}</div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* Popular Funds 2x2 */}
            {popularFunds.length > 0 && !search && !categoryChip && !collectionChip && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">Popular Funds</div>
                  <button className="gw-link-btn" onClick={() => document.getElementById('all-mf-section')?.scrollIntoView({ behavior: 'smooth' })}>View all ›</button>
                </div>
                <div className="gw-card-grid">
                  {popularFunds.map(f => (
                    <div key={f.code} className="gw-card" onClick={() => openFundDetail(f.code)}>
                      <div className="gw-avatar" style={{ background: f.logoColor, marginBottom: '12px' }}>{f.logoText}</div>
                      <div style={{ fontWeight: 700, fontSize: '0.92rem', minHeight: '42px' }}>{f.shortName}</div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: '14px' }}>
                        <span style={{ color: 'var(--gw-green)', fontWeight: 800, fontSize: '1.05rem' }}>+{f.returns.y3.toFixed(2)}%</span>
                        <span className="text-gw-muted" style={{ fontSize: '0.76rem' }}>3Y</span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* Collections */}
            <div className="gw-section-header">
              <div className="gw-section-title">Collections</div>
              {collectionChip && (
                <button className="gw-link-btn" onClick={() => setCollectionChip('')}>Clear filter</button>
              )}
            </div>
            <div className="tools-row">
              {COLLECTIONS.map(([key, label, icon]) => (
                <button
                  key={key}
                  className="tool-tile"
                  style={{ borderColor: collectionChip === key ? 'var(--gw-green)' : undefined }}
                  onClick={() => {
                    setCollectionChip(collectionChip === key ? '' : key);
                    document.getElementById('all-mf-section')?.scrollIntoView({ behavior: 'smooth' });
                  }}
                >
                  <div className="tool-icon">{icon}</div>
                  <span className="tool-label">{label}</span>
                </button>
              ))}
            </div>

            {/* Funds Beating Benchmark */}
            {beatingFunds.length > 0 && !search && !categoryChip && !collectionChip && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">Funds Beating Benchmark</div>
                  <button className="gw-link-btn" onClick={cycleFrame}>⇄ {retFrameLabel}</button>
                </div>
                <div className="gw-list-box">
                  {beatingFunds.map(f => (
                    <div key={f.code} className="gw-list-row" onClick={() => openFundDetail(f.code)}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <div className="gw-avatar" style={{ background: f.logoColor }}>{f.logoText}</div>
                        <div>
                          <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>{f.shortName}</div>
                          <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>vs {f.benchmark?.name}</div>
                        </div>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ color: 'var(--gw-green)', fontWeight: 800 }}>+{f.returns[retFrameKey].toFixed(2)}%</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>+{f.benchmark?.y3Return?.toFixed(2)}%</div>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* Rising Funds */}
            {risingFunds.length > 0 && !search && !categoryChip && !collectionChip && (
              <>
                <div className="gw-section-header">
                  <div className="gw-section-title">Rising Funds</div>
                </div>
                <div className="gw-card-grid">
                  {risingFunds.map(f => (
                    <div key={f.code} className="gw-card" onClick={() => openFundDetail(f.code)}>
                      <div className="gw-avatar" style={{ background: f.logoColor, marginBottom: '10px' }}>{f.logoText}</div>
                      <div style={{ fontWeight: 700, fontSize: '0.88rem', marginBottom: '8px' }}>{f.shortName}</div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem' }}>
                        <span style={{ color: 'var(--gw-green)', fontWeight: 700 }}>+{f.returns.m6.toFixed(2)}% <span className="text-gw-muted">6M</span></span>
                        <span style={{ color: 'var(--gw-green)', fontWeight: 700 }}>+{f.returns.y1.toFixed(2)}% <span className="text-gw-muted">1Y</span></span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* Products & Tools */}
            <div className="gw-section-header">
              <div className="gw-section-title">Products &amp; tools</div>
            </div>
            <div className="tools-row">
              <button className="tool-tile" onClick={handleImportExternal}>
                <div className="tool-icon">⬇️</div>
                <span className="tool-label">Import funds</span>
              </button>
              <button className="tool-tile" onClick={() => setShowNfoModal(true)}>
                <span className="tool-badge">{nfos.length || 4}</span>
                <div className="tool-icon">📢</div>
                <span className="tool-label">NFOs</span>
              </button>
              <button className="tool-tile" onClick={() => setShowCalcModal(true)}>
                <div className="tool-icon">%</div>
                <span className="tool-label">SIP calculator</span>
              </button>
              <button className="tool-tile" onClick={() => setShowCompareModal(true)}>
                <div className="tool-icon">⚖️</div>
                <span className="tool-label">Compare funds</span>
              </button>
              <button className="tool-tile" onClick={() => setShowCartModal(true)}>
                {cart.count > 0 && <span className="tool-badge">{cart.count}</span>}
                <div className="tool-icon">🛒</div>
                <span className="tool-label">Cart</span>
              </button>
            </div>

            {/* All Mutual Funds */}
            <div className="gw-section-header" id="all-mf-section">
              <div className="gw-section-title">All Mutual Funds</div>
              <button className="gw-link-btn" onClick={cycleFrame}>⇄ {retFrameLabel}</button>
            </div>

            <div className="chip-row" style={{ marginBottom: '12px' }}>
              <select className="form-select" style={{ maxWidth: '170px', padding: '7px 12px' }} value={sortBy} onChange={e => setSortBy(e.target.value)}>
                <option value="y3">Sort: 3Y Returns</option>
                <option value="y1">Sort: 1Y Returns</option>
                <option value="m6">Sort: 6M Returns</option>
                <option value="rating">Sort: 5★ Rating</option>
                <option value="expense">Sort: Low Expense</option>
              </select>
              {['', 'Index', 'Flexi Cap', 'Sectoral', 'Mid Cap', 'Small Cap', 'Large Cap', 'International', 'Commodity'].map(cat => (
                <button key={cat} className={`filter-chip${categoryChip === cat ? ' active' : ''}`} onClick={() => setCategoryChip(cat)}>
                  {cat === '' ? 'All' : (cat === 'Index' ? 'Index only' : cat)}
                </button>
              ))}
            </div>

            <input className="form-input" placeholder="Search mutual funds by name or AMC..." value={search} onChange={e => setSearch(e.target.value)} style={{ marginBottom: '14px' }} />

            <div className="text-gw-muted" style={{ fontSize: '0.82rem', marginBottom: '10px' }}>{liveFunds.length} funds</div>

            {loading ? <LoadingSpinner text="Loading mutual funds..." /> : (
              <div className="gw-list-box">
                {liveFunds.map(f => {
                  const val = f.returns?.[retFrameKey] ?? 0;
                  const gain = val >= 0;
                  return (
                    <div key={f.code} className="gw-list-row" onClick={() => openFundDetail(f.code)}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <div className="gw-avatar" style={{ background: f.logoColor }}>{f.logoText}</div>
                        <div>
                          <div style={{ fontWeight: 700, fontSize: '0.94rem' }}>{f.shortName}</div>
                          <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>
                            {f.subCategory} · {f.rating} ★ · NAV ₹{f.nav.toFixed(2)}
                          </div>
                        </div>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontWeight: 800, color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                          {gain ? '+' : ''}{val.toFixed(2)}%
                        </div>
                        <div className="text-gw-muted" style={{ fontSize: '0.74rem' }}>{retFrameShort}</div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}

        {/* =================== DASHBOARD TAB =================== */}
        {tab === 'dashboard' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <button className="btn btn-success" onClick={() => navigate('/login')}>Login to view MF Dashboard</button>
            </div>
          ) : (
            <>
              <div className="gw-summary-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div className="text-gw-muted" style={{ fontSize: '0.76rem', fontWeight: 700 }}>HOLDINGS ({holdingsData.count})</div>
                    <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2.1rem', fontWeight: 800 }}>
                      {formatInr(holdingsData.currentValueInr, { mask: true })}
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <button className="notif-btn" onClick={toggleHideBalances} title="Hide/show balance">{hideBalances ? '🙈' : '👁'}</button>
                    <button className="notif-btn" onClick={() => setShowCalcModal(true)} title="Projection Calculator">📊</button>
                  </div>
                </div>
                <div style={{ borderTop: '1px solid var(--gw-border)', marginTop: '16px', paddingTop: '14px', display: 'grid', gap: '8px', fontSize: '0.9rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="text-gw-muted">1D returns</span>
                    <strong style={{ color: holdingsData.dayReturnsInr >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                      {formatInr(holdingsData.dayReturnsInr, { signed: true, decimals: 2, mask: true })} ({holdingsData.dayReturnsPct}%)
                    </strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="text-gw-muted">Total returns</span>
                    <strong style={{ color: holdingsData.totalReturnsInr >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                      {formatInr(holdingsData.totalReturnsInr, { signed: true, mask: true })} ({holdingsData.totalReturnsPct}%)
                    </strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="text-gw-muted">Invested</span>
                    <strong>{formatInr(holdingsData.investedInr, { mask: true })}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="text-gw-muted">XIRR</span>
                    <strong style={{ color: '#00d09c' }}>{holdingsData.xirr}%</strong>
                  </div>
                </div>
              </div>

              <div className="gw-section-header">
                <span className="text-gw-muted" style={{ fontSize: '0.82rem' }}>Your Funds</span>
                <button className="gw-link-btn" onClick={() => setShowReturnsPct(p => !p)}>
                  ⇄ {showReturnsPct ? 'Returns (%)' : 'Current Value'}
                </button>
              </div>

              {holdingsData.holdings.length === 0 ? (
                <div className="gw-summary-card" style={{ textAlign: 'center' }}>
                  <p className="text-gw-muted" style={{ marginBottom: '12px' }}>No mutual fund holdings yet. Start an SIP or import external funds!</p>
                  <button className="btn btn-success btn-sm" onClick={handleImportExternal}>⬇ Import External Demo Portfolio</button>
                </div>
              ) : (
                <div className="gw-list-box" style={{ marginBottom: '16px' }}>
                  {holdingsData.holdings.map(h => {
                    const gain = h.returnsInr >= 0;
                    return (
                      <div key={h._id} className="gw-list-row" style={{ cursor: 'default' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <div className="gw-avatar" style={{ background: h.logoColor }}>{h.logoText}</div>
                          <div>
                            <div style={{ fontWeight: 700 }}>{h.fundName}</div>
                            <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>{h.investmentMode} · {h.units.toFixed(2)} units · Avg NAV ₹{h.avgNav.toFixed(2)}</div>
                          </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <div style={{ textAlign: 'right' }}>
                            <div style={{ fontWeight: 700, color: showReturnsPct ? (gain ? 'var(--gw-green)' : 'var(--gw-red)') : '#fff' }}>
                              {showReturnsPct ? formatInr(h.returnsInr, { signed: true, mask: true }) : formatInr(h.currentValueInr, { mask: true })}
                            </div>
                            <div style={{ fontSize: '0.75rem', color: gain ? 'var(--gw-green)' : 'var(--gw-red)' }}>
                              ({gain ? '+' : ''}{h.returnsPct}%)
                            </div>
                          </div>
                          <button className="btn btn-outline btn-sm" onClick={() => handleRedeem(h.fundCode)}>Redeem</button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              <button className="btn btn-outline btn-full" onClick={handleImportExternal}>
                ⬇ Refresh External Funds
              </button>
            </>
          )
        )}

        {/* =================== SIPs TAB =================== */}
        {tab === 'sips' && (
          !user ? (
            <div className="gw-summary-card" style={{ textAlign: 'center' }}>
              <button className="btn btn-success" onClick={() => navigate('/login')}>Login to manage SIPs</button>
            </div>
          ) : (
            <>
              <div className="gw-summary-card">
                <div className="text-gw-muted" style={{ fontSize: '0.76rem', fontWeight: 700, letterSpacing: '0.5px' }}>MONTHLY SIP AMOUNT</div>
                <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '2.1rem', fontWeight: 800, marginTop: '4px' }}>
                  {formatInr(sipsData.monthlyTotalInr, { mask: true })}
                </div>
              </div>

              <div className="gw-section-header">
                <div className="gw-section-title">Active SIPs ({sipsData.active.length})</div>
                <span className="text-gw-muted" style={{ fontSize: '0.8rem' }}>Sort by: Due date</span>
              </div>

              {sipsData.active.length === 0 ? (
                <div className="gw-summary-card" style={{ textAlign: 'center' }}>
                  <p className="text-gw-muted" style={{ marginBottom: '12px' }}>No active SIPs.</p>
                  <button className="btn btn-success btn-sm" onClick={handleImportExternal}>Load Sample Active SIPs</button>
                </div>
              ) : (
                <div style={{ display: 'grid', gap: '12px', marginBottom: '26px' }}>
                  {sipsData.active.map(s => (
                    <div key={s._id} className="gw-summary-card" style={{ marginBottom: 0, padding: '16px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <div className="gw-avatar" style={{ background: s.logoColor }}>{s.logoText}</div>
                          <div>
                            <div style={{ fontWeight: 700, fontSize: '0.94rem' }}>{s.fundName}</div>
                            <div style={{ fontSize: '0.88rem', marginTop: '2px' }}>
                              <strong>{formatInr(s.amountInr)}</strong>
                              <span className="text-gw-muted" style={{ fontSize: '0.75rem', marginLeft: '8px' }}>
                                Step-up {s.stepUpPct || 0}%/yr
                              </span>
                            </div>
                          </div>
                        </div>
                        <div className="gw-due-badge">
                          <div className="gw-due-day">{s.dueDayLabel}</div>
                          <div className="gw-due-month">{s.dueMonthLabel}</div>
                        </div>
                      </div>
                      {s.holidayNote && (
                        <div className="gw-holiday-note">{s.holidayNote}</div>
                      )}
                      <div style={{ display: 'flex', gap: '8px', marginTop: '12px', flexWrap: 'wrap' }}>
                        <button className="btn btn-success btn-sm" onClick={() => handleSipAction(s._id, 'execute-now')}>Pay Installment Now</button>
                        <button className="btn btn-outline btn-sm" onClick={() => { setEditSip(s); setEditSipAmt(String(s.amountInr)); setEditSipStepUp(String(s.stepUpPct || 10)); }}>Edit / Step-Up</button>
                        <button className="btn btn-outline btn-sm" onClick={() => handleSipAction(s._id, 'pause')}>Pause</button>
                        <button className="btn btn-ghost btn-sm" onClick={() => handleSipAction(s._id, 'cancel')}>Cancel SIP</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {sipsData.paused.length > 0 && (
                <>
                  <div className="gw-section-header">
                    <div className="gw-section-title">Paused SIPs ({sipsData.paused.length})</div>
                  </div>
                  <div className="gw-list-box" style={{ marginBottom: '20px' }}>
                    {sipsData.paused.map(s => (
                      <div key={s._id} className="gw-list-row" style={{ cursor: 'default' }}>
                        <div>
                          <div style={{ fontWeight: 700 }}>{s.shortName}</div>
                          <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>{formatInr(s.amountInr)} · Paused</div>
                        </div>
                        <button className="btn btn-success btn-sm" onClick={() => handleSipAction(s._id, 'restart')}>Resume</button>
                      </div>
                    ))}
                  </div>
                </>
              )}

              {sipsData.cancelled.length > 0 && (
                <>
                  <div className="gw-section-header">
                    <div className="gw-section-title">SIPs cancelled by you ({sipsData.cancelled.length})</div>
                  </div>
                  <div className="gw-list-box">
                    {sipsData.cancelled.map(s => (
                      <div key={s._id} className="gw-list-row" style={{ cursor: 'default' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                          <div className="gw-avatar" style={{ background: s.logoColor }}>{s.logoText}</div>
                          <div>
                            <div style={{ fontWeight: 700 }}>{s.shortName}</div>
                            <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>
                              {formatInr(s.amountInr)} • Cancelled {s.cancelledAt ? `on ${s.cancelledAt}` : ''}
                            </div>
                          </div>
                        </div>
                        <button className="btn btn-success btn-sm" onClick={() => handleSipAction(s._id, 'restart')}>Restart</button>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </>
          )
        )}

        {/* =================== WATCHLIST TAB =================== */}
        {tab === 'watchlist' && (
          <>
            <div className="gw-section-header" style={{ marginTop: 0 }}>
              <div className="gw-section-title">Mutual Fund Watchlist</div>
              <div style={{ display: 'flex', gap: '12px' }}>
                <button className="gw-link-btn" onClick={() => setShowEditWatchModal(true)}>Edit Watchlist</button>
                <button className="gw-link-btn" onClick={cycleFrame}>⇄ {retFrameLabel}</button>
              </div>
            </div>
            <div className="gw-list-box">
              {watchlist.length === 0 ? (
                <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>No funds in watchlist.</div>
              ) : watchlist.map(f => {
                const v = f.returns?.[retFrameKey] ?? 0;
                return (
                  <div key={f.code} className="gw-list-row" onClick={() => openFundDetail(f.code)}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <div className="gw-avatar" style={{ background: f.logoColor }}>{f.logoText}</div>
                      <div>
                        <div style={{ fontWeight: 700 }}>{f.shortName}</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>{f.subCategory}</div>
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontWeight: 800, color: v >= 0 ? 'var(--gw-green)' : 'var(--gw-red)' }}>{v.toFixed(2)}%</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.74rem' }}>{retFrameShort}</div>
                      </div>
                      <button className="btn btn-outline btn-sm" onClick={e => { e.stopPropagation(); handleToggleWatch(f.code); }}>Remove</button>
                    </div>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>

      {/* =================== FUND DETAIL & INVEST MODAL =================== */}
      {selectedFund && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setSelectedFund(null)}>
          <div className="modal-card" style={{ maxWidth: '580px', maxHeight: '90vh', overflowY: 'auto', background: '#13171d' }}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div className="gw-avatar" style={{ background: selectedFund.logoColor }}>{selectedFund.logoText}</div>
                <div>
                  <h2 style={{ fontSize: '1rem' }}>{selectedFund.shortName}</h2>
                  <div className="text-gw-muted" style={{ fontSize: '0.74rem' }}>{selectedFund.subCategory} · {selectedFund.rating}★ · {selectedFund.riskLevel} Risk</div>
                </div>
              </div>
              <button className="modal-close" onClick={() => setSelectedFund(null)}>✕</button>
            </div>

            {selectedFund.navHistory?.length > 0 && (
              <div style={{ height: '180px', marginBottom: '16px' }}>
                <Line
                  data={{
                    labels: selectedFund.navHistory.map(p => p.date),
                    datasets: [{
                      label: 'NAV (₹)',
                      data: selectedFund.navHistory.map(p => p.nav),
                      borderColor: '#00d09c',
                      backgroundColor: 'rgba(0,208,156,0.12)',
                      fill: true,
                      tension: 0.35,
                      pointRadius: 0,
                    }]
                  }}
                  options={{ responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } } } }}
                />
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '8px', marginBottom: '14px', textAlign: 'center', background: '#191e26', padding: '10px', borderRadius: '10px' }}>
              <div><div className="text-gw-muted" style={{ fontSize: '0.7rem' }}>NAV</div><strong>₹{selectedFund.nav.toFixed(2)}</strong></div>
              <div><div className="text-gw-muted" style={{ fontSize: '0.7rem' }}>3Y Return</div><strong style={{ color: 'var(--gw-green)' }}>{selectedFund.returns.y3}%</strong></div>
              <div><div className="text-gw-muted" style={{ fontSize: '0.7rem' }}>Expense</div><strong>{selectedFund.expenseRatio}%</strong></div>
              <div><div className="text-gw-muted" style={{ fontSize: '0.7rem' }}>AUM</div><strong>₹{selectedFund.aumCr}Cr</strong></div>
            </div>

            <div style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
              {['SIP', 'LUMPSUM'].map(m => (
                <button key={m} className={`filter-chip${investMode === m ? ' active' : ''}`} style={{ flex: 1, textAlign: 'center' }} onClick={() => setInvestMode(m)}>
                  {m === 'SIP' ? 'Monthly SIP' : 'One-time Lump Sum'}
                </button>
              ))}
              <button className="filter-chip" onClick={() => handleToggleWatch(selectedFund.code)}>★ Watch</button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: investMode === 'SIP' ? '2fr 1fr' : '1fr', gap: '10px', marginBottom: '14px' }}>
              <div>
                <label className="form-label">Amount (₹)</label>
                <input type="number" className="form-input" value={investAmount} onChange={e => setInvestAmount(e.target.value)} />
              </div>
              {investMode === 'SIP' && (
                <div>
                  <label className="form-label">SIP Date (1–28)</label>
                  <input type="number" min="1" max="28" className="form-input" value={sipDueDay} onChange={e => setSipDueDay(e.target.value)} />
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button className="btn btn-outline" style={{ flex: 1 }} onClick={() => handleInvest(true)}>+ Add to Cart</button>
              <button className="btn btn-success" style={{ flex: 2 }} onClick={() => handleInvest(false)}>
                {investMode === 'SIP' ? 'Start SIP' : 'Invest Now'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* =================== SIP CALCULATOR MODAL =================== */}
      {showCalcModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowCalcModal(false)}>
          <div className="modal-card" style={{ maxWidth: '560px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>SIP &amp; Step-Up Wealth Calculator</h2>
              <button className="modal-close" onClick={() => setShowCalcModal(false)}>✕</button>
            </div>
            <div style={{ display: 'grid', gap: '10px', marginBottom: '14px' }}>
              <label className="form-label">Monthly SIP: <strong>{formatInr(calcInput.monthlyInr)}</strong></label>
              <input type="range" min="500" max="100000" step="500" value={calcInput.monthlyInr} onChange={e => setCalcInput(c => ({ ...c, monthlyInr: +e.target.value }))} />
              <label className="form-label">Expected Annual Return: <strong>{calcInput.annualReturnPct}%</strong></label>
              <input type="range" min="4" max="30" step="0.5" value={calcInput.annualReturnPct} onChange={e => setCalcInput(c => ({ ...c, annualReturnPct: +e.target.value }))} />
              <label className="form-label">Time Period: <strong>{calcInput.years} Years</strong></label>
              <input type="range" min="1" max="35" step="1" value={calcInput.years} onChange={e => setCalcInput(c => ({ ...c, years: +e.target.value }))} />
              <label className="form-label">Annual Step-Up: <strong>{calcInput.stepUpPct}%</strong></label>
              <input type="range" min="0" max="25" step="1" value={calcInput.stepUpPct} onChange={e => setCalcInput(c => ({ ...c, stepUpPct: +e.target.value }))} />
            </div>
            {calcResult && (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px', background: '#191e26', padding: '12px', borderRadius: '10px', marginBottom: '14px', textAlign: 'center' }}>
                  <div><div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>Invested</div><strong>{formatInr(calcResult.invested)}</strong></div>
                  <div><div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>Est. Gains</div><strong style={{ color: 'var(--gw-green)' }}>{formatInr(calcResult.estimatedReturns)}</strong></div>
                  <div><div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>Total Value</div><strong style={{ color: '#00d09c', fontSize: '1.05rem' }}>{formatInr(calcResult.totalValue)}</strong></div>
                </div>
                <div style={{ height: '180px' }}>
                  <Line
                    data={{
                      labels: calcResult.yearlyBreakdown.map(y => `Y${y.year}`),
                      datasets: [
                        { label: 'Projected Value', data: calcResult.yearlyBreakdown.map(y => y.estimatedValue), borderColor: '#00d09c', backgroundColor: 'rgba(0,208,156,0.12)', fill: true, tension: 0.3 },
                        { label: 'Invested Amount', data: calcResult.yearlyBreakdown.map(y => y.invested), borderColor: '#5367ff', tension: 0.3 },
                      ]
                    }}
                    options={{ responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#94a3b8' } } }, scales: { x: { ticks: { color: '#94a3b8' } }, y: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } } } }}
                  />
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* =================== COMPARE FUNDS MODAL =================== */}
      {showCompareModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowCompareModal(false)}>
          <div className="modal-card" style={{ maxWidth: '680px', maxHeight: '88vh', overflowY: 'auto', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>Compare Mutual Funds</h2>
              <button className="modal-close" onClick={() => setShowCompareModal(false)}>✕</button>
            </div>
            <div className="chip-row" style={{ marginBottom: '14px' }}>
              {funds.slice(0, 8).map(f => {
                const active = compareCodes.includes(f.code);
                return (
                  <button key={f.code} className={`filter-chip${active ? ' active' : ''}`} onClick={() => {
                    setCompareCodes(prev => active ? prev.filter(c => c !== f.code) : (prev.length < 3 ? [...prev, f.code] : prev));
                  }}>
                    {f.shortName.split(' ').slice(0, 2).join(' ')}
                  </button>
                );
              })}
            </div>
            {compareResult.length > 0 && (
              <div style={{ overflowX: 'auto' }}>
                <table className="oc-table">
                  <thead>
                    <tr>
                      <th style={{ textAlign: 'left' }}>Metric</th>
                      {compareResult.map(f => <th key={f.code}>{f.shortName.split(' ').slice(0, 3).join(' ')}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ['Category', f => f.category],
                      ['Rating', f => `${f.rating} ★`],
                      ['NAV', f => `₹${f.nav.toFixed(2)}`],
                      ['1Y Return', f => `${f.returns.y1}%`],
                      ['3Y Return', f => `${f.returns.y3}%`],
                      ['5Y Return', f => `${f.returns.y5}%`],
                      ['Expense Ratio', f => `${f.expenseRatio}%`],
                      ['AUM (Cr)', f => `₹${f.aumCr}`],
                      ['Exit Load', f => f.exitLoad],
                    ].map(([label, fn]) => (
                      <tr key={label}>
                        <td style={{ textAlign: 'left', color: 'var(--text-secondary)', fontWeight: 600 }}>{label}</td>
                        {compareResult.map(f => <td key={f.code} style={{ fontWeight: 700 }}>{fn(f)}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* =================== NFO MODAL =================== */}
      {showNfoModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowNfoModal(false)}>
          <div className="modal-card" style={{ maxWidth: '520px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>Open NFOs ({nfos.length})</h2>
              <button className="modal-close" onClick={() => setShowNfoModal(false)}>✕</button>
            </div>
            <div className="gw-list-box">
              {nfos.map(n => (
                <div key={n.code} className="gw-list-row" style={{ cursor: 'default' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <div className="gw-avatar" style={{ background: n.logoColor }}>{n.logoText}</div>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>{n.name}</div>
                      <div className="text-gw-muted" style={{ fontSize: '0.74rem' }}>Closes {n.closeDate} · NAV ₹{n.nfoNav.toFixed(2)} · Min ₹{n.minInvest}</div>
                    </div>
                  </div>
                  <button className="btn btn-success btn-sm" onClick={() => handleSubscribeNfo(n)}>Apply</button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* =================== CART MODAL =================== */}
      {showCartModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowCartModal(false)}>
          <div className="modal-card" style={{ maxWidth: '480px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>Mutual Fund Cart ({cart.count})</h2>
              <button className="modal-close" onClick={() => setShowCartModal(false)}>✕</button>
            </div>
            {cart.items.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-secondary)' }}>Your cart is empty.</div>
            ) : (
              <>
                <div className="gw-list-box" style={{ marginBottom: '14px' }}>
                  {cart.items.map(i => (
                    <div key={i._id} className="gw-list-row" style={{ cursor: 'default' }}>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>{i.shortName}</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.75rem' }}>{i.investmentType} · {formatInr(i.amountInr)}</div>
                      </div>
                      <button className="btn btn-ghost btn-sm" onClick={() => handleRemoveCartItem(i._id)}>✕</button>
                    </div>
                  ))}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '14px', fontSize: '0.95rem' }}>
                  <span className="text-gw-muted">Total Payable</span>
                  <strong style={{ color: '#00d09c' }}>{formatInr(cart.totalInr)}</strong>
                </div>
                <button className="btn btn-success btn-full" onClick={handleCheckoutCart}>Checkout All Orders</button>
              </>
            )}
          </div>
        </div>
      )}

      {/* =================== EDIT / STEP-UP SIP MODAL =================== */}
      {editSip && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setEditSip(null)}>
          <div className="modal-card" style={{ maxWidth: '420px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.05rem' }}>Edit / Step-Up SIP</h2>
              <button className="modal-close" onClick={() => setEditSip(null)}>✕</button>
            </div>
            <div className="text-gw-muted" style={{ fontSize: '0.82rem', marginBottom: '12px' }}>{editSip.fundName}</div>
            <label className="form-label">Monthly SIP Amount (₹)</label>
            <input type="number" className="form-input" value={editSipAmt} onChange={e => setEditSipAmt(e.target.value)} style={{ marginBottom: '12px' }} />
            <label className="form-label">Annual Step-Up (%)</label>
            <input type="number" min="0" max="50" className="form-input" value={editSipStepUp} onChange={e => setEditSipStepUp(e.target.value)} style={{ marginBottom: '16px' }} />
            <button className="btn btn-success btn-full" onClick={handleSaveSipEdit}>Save SIP Changes</button>
          </div>
        </div>
      )}

      {/* =================== EDIT WATCHLIST MODAL =================== */}
      {showEditWatchModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowEditWatchModal(false)}>
          <div className="modal-card" style={{ maxWidth: '520px', maxHeight: '85vh', overflowY: 'auto', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.05rem' }}>Add / Remove Funds in Watchlist</h2>
              <button className="modal-close" onClick={() => setShowEditWatchModal(false)}>✕</button>
            </div>
            <div className="gw-list-box">
              {funds.map(f => {
                const inList = watchlist.some(w => w.code === f.code);
                return (
                  <div key={f.code} className="gw-list-row" style={{ cursor: 'default' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <div className="gw-avatar" style={{ background: f.logoColor, width: '32px', height: '32px', fontSize: '0.7rem' }}>{f.logoText}</div>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.86rem' }}>{f.shortName}</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>{f.subCategory}</div>
                      </div>
                    </div>
                    <button className={`btn btn-sm ${inList ? 'btn-ghost' : 'btn-success'}`} onClick={() => handleToggleWatch(f.code)}>
                      {inList ? 'Remove' : '+ Add'}
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default MutualFundsHub;
