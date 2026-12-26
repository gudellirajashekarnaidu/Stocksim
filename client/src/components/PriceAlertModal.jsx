import React, { useState, useContext } from 'react';
import api from '../api/axiosClient';
import { CurrencyContext } from '../context/CurrencyContext';

const PriceAlertModal = ({ stock, onClose, onCreated }) => {
  const { formatNative } = useContext(CurrencyContext);
  const currency = stock?.currency || 'USD';
  const [targetPrice, setTargetPrice] = useState(stock ? stock.currentPrice : 100);
  const [condition, setCondition] = useState('ABOVE');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (!stock) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const { data } = await api.post('/alerts', {
        stockId: stock._id,
        targetPrice: parseFloat(targetPrice),
        condition
      });
      if (onCreated) onCreated(data);
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to set price alert');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal-card" style={{ maxWidth: '420px', background: '#13171d' }}>
        <div className="modal-header">
          <h2 style={{ fontSize: '1.08rem', fontWeight: '700' }}>🔔 Set Price Alert</h2>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: '16px', background: '#191e26', borderRadius: '10px', padding: '12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <span className="stock-symbol" style={{ fontSize: '0.8rem' }}>{stock.symbol}</span>
              <span style={{ marginLeft: '8px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{stock.companyName}</span>
            </div>
            <div style={{ fontWeight: '700', fontFamily: 'Outfit,sans-serif' }}>
              {formatNative(stock.currentPrice, currency)}
            </div>
          </div>

          <div style={{ marginBottom: '14px' }}>
            <label className="form-label">Alert Trigger Condition</label>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button type="button" onClick={() => setCondition('ABOVE')} style={{
                flex: 1, padding: '10px', borderRadius: '8px', border: '1px solid var(--gw-border)', cursor: 'pointer', fontWeight: '700',
                background: condition === 'ABOVE' ? 'var(--gw-green)' : 'transparent',
                color: condition === 'ABOVE' ? '#051510' : 'var(--text-secondary)'
              }}>▲ Rises Above</button>
              <button type="button" onClick={() => setCondition('BELOW')} style={{
                flex: 1, padding: '10px', borderRadius: '8px', border: '1px solid var(--gw-border)', cursor: 'pointer', fontWeight: '700',
                background: condition === 'BELOW' ? 'var(--gw-red)' : 'transparent',
                color: condition === 'BELOW' ? '#fff' : 'var(--text-secondary)'
              }}>▼ Drops Below</button>
            </div>
          </div>

          <div style={{ marginBottom: '20px' }}>
            <label className="form-label">Target Trigger Price ({currency === 'INR' ? '₹' : '$'})</label>
            <input type="number" step="0.01" value={targetPrice} onChange={e => setTargetPrice(e.target.value)}
              className="form-input" style={{ fontSize: '1.2rem', fontWeight: '700', textAlign: 'center', fontFamily: 'Outfit,sans-serif' }} required />
          </div>

          {error && <div className="alert alert-error" style={{ marginBottom: '14px' }}>⚠️ {error}</div>}

          <div style={{ display: 'flex', gap: '10px' }}>
            <button type="button" className="btn btn-outline" style={{ flex: 1 }} onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-success" style={{ flex: 2 }} disabled={loading}>
              {loading ? 'Setting Alert...' : '🔔 Set Active Alert'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default PriceAlertModal;
