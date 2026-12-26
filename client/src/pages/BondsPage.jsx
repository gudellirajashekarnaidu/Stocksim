import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import Toast from '../components/Toast';

const BondsPage = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatInr } = useContext(CurrencyContext);
  const navigate = useNavigate();

  const [bonds, setBonds] = useState([]);
  const [holdings, setHoldings] = useState({ holdings: [], totalInvestedInr: 0, estimatedAnnualIncomeInr: 0 });
  const [selectedBond, setSelectedBond] = useState(null);
  const [units, setUnits] = useState(1);
  const [toast, setToast] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const bRes = await api.get('/bonds');
      setBonds(bRes.data || []);
      if (user) {
        const hRes = await api.get('/bonds/holdings');
        setHoldings(hRes.data);
      }
    } catch {}
  }, [user]);

  useEffect(() => { loadData(); }, [loadData]);

  const handleBuy = async () => {
    if (!user) { navigate('/login'); return; }
    try {
      const { data } = await api.post('/bonds/buy', { bondCode: selectedBond.code, units });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setSelectedBond(null);
      setUnits(1);
      loadData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Bond purchase failed', type: 'error' });
    }
  };

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container">
        <div className="gw-section-header" style={{ marginTop: 0 }}>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800 }}>Fixed Income &amp; Bonds</h1>
        </div>

        {user && (
          <div className="gw-summary-card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '16px' }}>
            <div>
              <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>TOTAL BONDS INVESTED</div>
              <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.8rem', fontWeight: 800 }}>{formatInr(holdings.totalInvestedInr, { mask: true })}</div>
            </div>
            <div>
              <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>EST. ANNUAL COUPON INCOME</div>
              <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.8rem', fontWeight: 800, color: 'var(--gw-green)' }}>{formatInr(holdings.estimatedAnnualIncomeInr, { mask: true })}</div>
            </div>
          </div>
        )}

        <div className="gw-card-grid">
          {bonds.map(b => (
            <div key={b.code} className="gw-card" onClick={() => setSelectedBond(b)}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <div className="gw-avatar" style={{ background: b.logoColor }}>{b.logoText}</div>
                <span style={{ fontSize: '0.72rem', fontWeight: 700, padding: '3px 8px', borderRadius: '6px', background: 'rgba(0,208,156,0.12)', color: 'var(--gw-green)' }}>
                  {b.bondType} · {b.rating}
                </span>
              </div>
              <div style={{ fontWeight: 700, fontSize: '0.96rem', minHeight: '42px' }}>{b.name}</div>
              <div className="text-gw-muted" style={{ fontSize: '0.78rem', marginBottom: '12px' }}>{b.description}</div>
              <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.35rem', fontWeight: 800, color: '#00d09c' }}>
                {b.yieldPct.toFixed(2)}% p.a.
              </div>
              <div className="text-gw-muted" style={{ fontSize: '0.78rem', display: 'flex', justifyContent: 'space-between', marginTop: '6px' }}>
                <span>{b.tenureMonths} months · {b.couponFreq}</span>
                <span>Min {formatInr(b.minInvestment)}</span>
              </div>
            </div>
          ))}
        </div>

        {holdings.holdings.length > 0 && (
          <>
            <div className="gw-section-header">
              <div className="gw-section-title">Your Bond Holdings</div>
            </div>
            <div className="gw-list-box">
              {holdings.holdings.map(h => (
                <div key={h._id} className="gw-list-row" style={{ cursor: 'default' }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{h.bondName}</div>
                    <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>{h.units} unit(s) · {h.yieldPct}% · Maturity {h.maturityDate}</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontWeight: 700 }}>{formatInr(h.investedInr)}</div>
                    <div style={{ fontSize: '0.76rem', color: 'var(--gw-green)' }}>+{formatInr(h.annualCouponInr)}/yr</div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {selectedBond && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setSelectedBond(null)}>
          <div className="modal-card" style={{ maxWidth: '420px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.05rem' }}>{selectedBond.name}</h2>
              <button className="modal-close" onClick={() => setSelectedBond(null)}>✕</button>
            </div>
            <div className="text-gw-muted" style={{ fontSize: '0.82rem', marginBottom: '12px' }}>
              Face Value: {formatInr(selectedBond.faceValue)} · Yield: <strong style={{ color: '#00d09c' }}>{selectedBond.yieldPct}%</strong> · Payout: {selectedBond.couponFreq}
            </div>
            <label className="form-label">Units to Buy</label>
            <input type="number" min="1" max="500" className="form-input" value={units} onChange={e => setUnits(Math.max(1, parseInt(e.target.value) || 1))} style={{ marginBottom: '14px' }} />
            <div style={{ background: '#191e26', padding: '12px', borderRadius: '10px', marginBottom: '14px', fontSize: '0.86rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                <span className="text-gw-muted">Investment Amount</span>
                <strong>{formatInr(selectedBond.faceValue * units)}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-gw-muted">Est. Annual Interest</span>
                <strong style={{ color: '#00d09c' }}>{formatInr(selectedBond.faceValue * units * selectedBond.yieldPct / 100)}</strong>
              </div>
            </div>
            <button className="btn btn-success btn-full" onClick={handleBuy}>Invest in Bond</button>
          </div>
        </div>
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default BondsPage;
