import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import Toast from '../components/Toast';

const IpoPage = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatInr } = useContext(CurrencyContext);
  const navigate = useNavigate();

  const [ipos, setIpos] = useState([]);
  const [applications, setApplications] = useState([]);
  const [selectedIpo, setSelectedIpo] = useState(null);
  const [lots, setLots] = useState(1);
  const [bidPrice, setBidPrice] = useState(0);
  const [toast, setToast] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const iRes = await api.get('/ipos');
      setIpos(iRes.data || []);
      if (user) {
        const aRes = await api.get('/ipos/applications');
        setApplications(aRes.data || []);
      }
    } catch {}
  }, [user]);

  useEffect(() => { loadData(); }, [loadData]);

  const handleApply = async () => {
    if (!user) { navigate('/login'); return; }
    try {
      const { data } = await api.post('/ipos/apply', {
        ipoCode: selectedIpo.code,
        lots,
        bidPrice,
        upiId: 'stocksim@upi',
      });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setSelectedIpo(null);
      loadData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'IPO application failed', type: 'error' });
    }
  };

  const handleSimulateAllotment = async (appId) => {
    try {
      const { data } = await api.post(`/ipos/${appId}/simulate-allotment`);
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: data.allotted ? 'success' : 'info' });
      loadData();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Allotment simulation failed', type: 'error' });
    }
  };

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container">
        <h1 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: '20px' }}>IPO Center (Open, Upcoming &amp; Closed)</h1>

        <div className="gw-card-grid" style={{ marginBottom: '26px' }}>
          {ipos.map(ipo => {
            const isOpen = ipo.status === 'OPEN';
            return (
              <div key={ipo.code} className="gw-card" style={{ cursor: 'default' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                  <span style={{
                    fontSize: '0.7rem', fontWeight: 800, padding: '3px 8px', borderRadius: '6px',
                    background: isOpen ? 'rgba(0,208,156,0.16)' : 'rgba(255,255,255,0.08)',
                    color: isOpen ? 'var(--gw-green)' : 'var(--text-secondary)',
                  }}>
                    {ipo.status}
                  </span>
                  <span style={{ fontSize: '0.76rem', color: 'var(--gw-green)', fontWeight: 700 }}>
                    GMP +{ipo.gmpPct}%
                  </span>
                </div>
                <div style={{ fontWeight: 800, fontSize: '1rem', marginBottom: '4px' }}>{ipo.name}</div>
                <div className="text-gw-muted" style={{ fontSize: '0.76rem', marginBottom: '10px' }}>{ipo.sector} · Issue ₹{ipo.issueSizeCr} Cr</div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', fontSize: '0.78rem', background: '#191e26', padding: '10px', borderRadius: '8px', marginBottom: '12px' }}>
                  <div><span className="text-gw-muted">Price Band</span><div style={{ fontWeight: 700 }}>₹{ipo.priceBandLow}–₹{ipo.priceBandHigh}</div></div>
                  <div><span className="text-gw-muted">Lot Size</span><div style={{ fontWeight: 700 }}>{ipo.lotSize} shares</div></div>
                  <div><span className="text-gw-muted">Subscription</span><div style={{ fontWeight: 700, color: '#00d09c' }}>{ipo.subscription?.total}x</div></div>
                  <div><span className="text-gw-muted">Dates</span><div style={{ fontWeight: 700 }}>{ipo.openDate.slice(5)} → {ipo.closeDate.slice(5)}</div></div>
                </div>
                {isOpen && (
                  <button className="btn btn-success btn-full btn-sm" onClick={() => { setSelectedIpo(ipo); setBidPrice(ipo.priceBandHigh); setLots(1); }}>
                    Apply for IPO
                  </button>
                )}
              </div>
            );
          })}
        </div>

        {applications.length > 0 && (
          <>
            <div className="gw-section-header">
              <div className="gw-section-title">Your IPO Applications</div>
            </div>
            <div className="gw-list-box">
              {applications.map(a => (
                <div key={a._id} className="gw-list-row" style={{ cursor: 'default' }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{a.ipoName}</div>
                    <div className="text-gw-muted" style={{ fontSize: '0.76rem' }}>
                      {a.lots} lot(s) ({a.shares} shares) @ ₹{a.bidPrice} · Blocked {formatInr(a.amountBlockedInr)}
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <span style={{
                      fontSize: '0.75rem', fontWeight: 700,
                      color: a.status === 'ALLOTTED' ? 'var(--gw-green)' : (a.status === 'NOT_ALLOTTED' ? 'var(--gw-red)' : '#f59e0b')
                    }}>
                      {a.status}
                    </span>
                    {a.status === 'MANDATE_BLOCKED' && (
                      <button className="btn btn-primary btn-sm" onClick={() => handleSimulateAllotment(a._id)}>
                        Simulate Allotment
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {selectedIpo && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setSelectedIpo(null)}>
          <div className="modal-card" style={{ maxWidth: '420px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.05rem' }}>Apply · {selectedIpo.name}</h2>
              <button className="modal-close" onClick={() => setSelectedIpo(null)}>✕</button>
            </div>
            <label className="form-label">Lots (1 lot = {selectedIpo.lotSize} shares)</label>
            <input type="number" min="1" max="15" className="form-input" value={lots} onChange={e => setLots(Math.max(1, parseInt(e.target.value) || 1))} style={{ marginBottom: '12px' }} />
            <label className="form-label">Bid Price (₹{selectedIpo.priceBandLow} – ₹{selectedIpo.priceBandHigh})</label>
            <input type="number" min={selectedIpo.priceBandLow} max={selectedIpo.priceBandHigh} className="form-input" value={bidPrice} onChange={e => setBidPrice(+e.target.value)} style={{ marginBottom: '14px' }} />
            <div style={{ background: '#191e26', padding: '12px', borderRadius: '10px', marginBottom: '14px', fontSize: '0.86rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-gw-muted">ASBA Mandate Amount</span>
                <strong style={{ color: '#00d09c' }}>{formatInr(lots * selectedIpo.lotSize * bidPrice)}</strong>
              </div>
            </div>
            <button className="btn btn-success btn-full" onClick={handleApply}>Block Funds &amp; Submit Bid</button>
          </div>
        </div>
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default IpoPage;
