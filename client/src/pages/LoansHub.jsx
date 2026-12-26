import React, { useEffect, useState, useContext, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';
import Toast from '../components/Toast';

const calcEmi = (p, ratePct, months) => {
  const r = ratePct / 100 / 12;
  const f = Math.pow(1 + r, months);
  return Math.round((p * r * f) / (f - 1));
};

const LoansHub = () => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatInr } = useContext(CurrencyContext);
  const navigate = useNavigate();

  const [summary, setSummary] = useState({ loans: [], totalOutstandingInr: 0, lasEligibility: { equityValueInr: 0, mfValueInr: 0, totalCollateralInr: 0, maxCreditLimitInr: 0, drawnAmountInr: 0, availableCreditInr: 0, interestRatePct: 10.5 } });
  const [modalType, setModalType] = useState(null); // 'PERSONAL' | 'LAS'
  const [personalAmt, setPersonalAmt] = useState(200000);
  const [personalTenure, setPersonalTenure] = useState(24);
  const [lasAmt, setLasAmt] = useState(50000);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);

  const loadSummary = useCallback(async () => {
    if (!user) return;
    try {
      const { data } = await api.get('/loans/summary');
      setSummary(data);
    } catch {}
  }, [user]);

  useEffect(() => { loadSummary(); }, [loadSummary]);

  const handlePersonalLoan = async () => {
    if (!user) { navigate('/login'); return; }
    setLoading(true);
    try {
      const { data } = await api.post('/loans/personal', { amountInr: personalAmt, tenureMonths: personalTenure, purpose: 'Trading & Personal Liquidity' });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setModalType(null);
      loadSummary();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Loan disbursement failed', type: 'error' });
    }
    setLoading(false);
  };

  const handleLasLoan = async () => {
    if (!user) { navigate('/login'); return; }
    setLoading(true);
    try {
      const { data } = await api.post('/loans/las', { amountInr: lasAmt });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      setModalType(null);
      loadSummary();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'LAS withdrawal failed', type: 'error' });
    }
    setLoading(false);
  };

  const handleRepay = async (loan) => {
    const payAmt = Math.min(loan.outstandingInr, loan.emiInr || loan.outstandingInr);
    try {
      const { data } = await api.post(`/loans/${loan._id}/repay`, { amountInr: payAmt });
      updateBalanceLocally(data.balance);
      setToast({ message: data.message, type: 'success' });
      loadSummary();
    } catch (err) {
      setToast({ message: err.response?.data?.detail || 'Repayment failed', type: 'error' });
    }
  };

  const elig = summary.lasEligibility;
  const estEmi = calcEmi(personalAmt, 11.49, personalTenure);

  return (
    <div className="page-wrapper" style={{ paddingTop: '20px' }}>
      <div className="container" style={{ maxWidth: '820px' }}>
        <h1 style={{ fontSize: '1.55rem', fontWeight: 800, marginBottom: '20px' }}>Loans</h1>

        {/* Personal Loan Card (matching Screenshot 10) */}
        <div
          className="gw-summary-card"
          style={{ cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', minHeight: '165px' }}
          onClick={() => setModalType('PERSONAL')}
        >
          <div>
            <div style={{ fontSize: '1.25rem', fontWeight: 700, color: '#fff' }}>Personal loan</div>
            <div className="text-gw-muted" style={{ fontSize: '0.92rem', marginTop: '4px' }}>Hassle free · Instant virtual disbursal</div>
            <div style={{ marginTop: '18px', color: 'var(--gw-green)', fontWeight: 700, fontSize: '0.9rem' }}>
              @ 11.49% p.a. · EMI Calculator ›
            </div>
          </div>
          <div style={{ fontSize: '4.2rem', opacity: 0.9 }}>💼</div>
        </div>

        {/* Loan Against Securities Card (matching Screenshot 10) */}
        <div
          className="gw-summary-card"
          style={{ cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', minHeight: '185px' }}
          onClick={() => setModalType('LAS')}
        >
          <div>
            <div style={{ fontSize: '1.25rem', fontWeight: 700, color: '#fff' }}>Loan against Securities</div>
            <div className="text-gw-muted" style={{ fontSize: '0.92rem', marginTop: '4px' }}>@10.5% p.a.</div>
            <div style={{ marginTop: '22px' }}>
              <div className="text-gw-muted" style={{ fontSize: '0.84rem' }}>Get up to</div>
              <div style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1.9rem', fontWeight: 800, color: '#fff' }}>₹15 Cr</div>
            </div>
            {user && elig.availableCreditInr > 0 && (
              <div style={{ color: 'var(--gw-green)', fontSize: '0.8rem', fontWeight: 700, marginTop: '6px' }}>
                Your live eligible limit: {formatInr(elig.availableCreditInr)}
              </div>
            )}
          </div>
          <div style={{ fontSize: '4.2rem', opacity: 0.9 }}>🏦</div>
        </div>

        {/* Active Loans Tracker */}
        {user && (
          <>
            <div className="gw-section-header">
              <div className="gw-section-title">Your Loans ({summary.loans.length})</div>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                Outstanding: <strong style={{ color: '#fff' }}>{formatInr(summary.totalOutstandingInr)}</strong>
              </span>
            </div>

            {summary.loans.length === 0 ? (
              <div className="gw-summary-card" style={{ textAlign: 'center', color: 'var(--text-secondary)' }}>
                No active loans. Tap a card above to simulate instant liquidity.
              </div>
            ) : (
              <div className="gw-list-box">
                {summary.loans.map(l => (
                  <div key={l._id} className="gw-list-row" style={{ cursor: 'default' }}>
                    <div>
                      <div style={{ fontWeight: 700 }}>
                        {l.loanType === 'LAS' ? 'Loan against Securities' : 'Personal Loan'} · <span style={{ color: l.status === 'ACTIVE' ? '#f59e0b' : 'var(--gw-green)', fontSize: '0.78rem' }}>{l.status}</span>
                      </div>
                      <div className="text-gw-muted" style={{ fontSize: '0.78rem' }}>
                        Principal {formatInr(l.principalInr)} · {l.interestRatePct}% p.a. · EMI {formatInr(l.emiInr)}/mo
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontWeight: 800 }}>{formatInr(l.outstandingInr)}</div>
                        <div className="text-gw-muted" style={{ fontSize: '0.72rem' }}>Balance</div>
                      </div>
                      {l.status === 'ACTIVE' && (
                        <button className="btn btn-success btn-sm" onClick={() => handleRepay(l)}>Pay EMI</button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        <div style={{ textAlign: 'center', marginTop: '28px', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
          Our Lending Partners (Simulated): Groww Credit · HDFC Securities · Bajaj Finserv · Tata Capital
        </div>
      </div>

      {/* Personal Loan Modal */}
      {modalType === 'PERSONAL' && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setModalType(null)}>
          <div className="modal-card" style={{ maxWidth: '460px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>Personal Loan Simulator</h2>
              <button className="modal-close" onClick={() => setModalType(null)}>✕</button>
            </div>
            <label className="form-label">Loan Amount: <strong>{formatInr(personalAmt)}</strong></label>
            <input type="range" min="10000" max="2500000" step="10000" value={personalAmt} onChange={e => setPersonalAmt(+e.target.value)} style={{ width: '100%', marginBottom: '12px' }} />
            <label className="form-label">Tenure: <strong>{personalTenure} months</strong></label>
            <input type="range" min="6" max="60" step="6" value={personalTenure} onChange={e => setPersonalTenure(+e.target.value)} style={{ width: '100%', marginBottom: '16px' }} />
            <div style={{ background: '#191e26', borderRadius: '10px', padding: '14px', marginBottom: '16px', fontSize: '0.86rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}><span className="text-gw-muted">Interest Rate</span><strong>11.49% p.a.</strong></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}><span className="text-gw-muted">Monthly EMI</span><strong style={{ color: '#00d09c' }}>{formatInr(estEmi)}</strong></div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}><span className="text-gw-muted">Total Payable</span><strong>{formatInr(estEmi * personalTenure)}</strong></div>
            </div>
            <button className="btn btn-success btn-full" disabled={loading} onClick={handlePersonalLoan}>
              {loading ? 'Disbursing...' : 'Credit Instant Virtual Loan'}
            </button>
          </div>
        </div>
      )}

      {/* LAS Modal */}
      {modalType === 'LAS' && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setModalType(null)}>
          <div className="modal-card" style={{ maxWidth: '480px', background: '#13171d' }}>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem' }}>Loan against Securities (@10.5% p.a.)</h2>
              <button className="modal-close" onClick={() => setModalType(null)}>✕</button>
            </div>
            <div style={{ background: '#191e26', borderRadius: '10px', padding: '14px', marginBottom: '14px', fontSize: '0.84rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}><span className="text-gw-muted">Stocks Collateral (50% LTV)</span><strong>{formatInr(elig.equityValueInr)}</strong></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}><span className="text-gw-muted">Mutual Funds Collateral (55% LTV)</span><strong>{formatInr(elig.mfValueInr)}</strong></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--gw-border)', paddingTop: '6px', marginTop: '6px' }}>
                <span className="text-gw-muted">Available Credit Limit</span>
                <strong style={{ color: '#00d09c' }}>{formatInr(elig.availableCreditInr)}</strong>
              </div>
            </div>
            <label className="form-label">Amount to Draw (₹)</label>
            <input type="number" className="form-input" value={lasAmt} onChange={e => setLasAmt(+e.target.value)} style={{ marginBottom: '12px' }} />
            <div className="text-gw-muted" style={{ fontSize: '0.78rem', marginBottom: '14px' }}>
              Est. monthly interest-only payout: <strong>{formatInr(Math.round((lasAmt * 0.105) / 12))}</strong>
            </div>
            <button className="btn btn-success btn-full" disabled={loading || lasAmt > elig.availableCreditInr} onClick={handleLasLoan}>
              {elig.availableCreditInr < 5000 ? 'Hold stocks/MFs to unlock LAS' : (loading ? 'Activating...' : 'Pledge & Draw Cash')}
            </button>
          </div>
        </div>
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}
    </div>
  );
};

export default LoansHub;
