import React, { useState, useContext, useEffect } from 'react';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';

const TradeModal = ({ stock, onClose, onSuccess, defaultProduct = 'CNC' }) => {
  const { user, updateBalanceLocally } = useContext(AuthContext);
  const { formatNative, formatMoney, USD_INR } = useContext(CurrencyContext);
  const [qty, setQty] = useState(1);
  const [tradeAction, setTradeAction] = useState('BUY');
  const [orderStyle, setOrderStyle] = useState('MARKET');
  const [productType, setProductType] = useState(defaultProduct);
  const [targetPrice, setTargetPrice] = useState(stock ? stock.currentPrice : 100);
  const [ownedShares, setOwnedShares] = useState(0);
  const [charges, setCharges] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [step, setStep] = useState('form');
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (!user || !stock?._id) return;
    api.get('/trade/portfolio').then(res => {
      const h = (res.data?.holdings || []).find(item => item.stockId === stock._id);
      setOwnedShares(h ? h.quantity : 0);
    }).catch(() => {});
  }, [user, stock?._id]);

  if (!stock) return null;

  const currency = stock.currency || 'USD';
  const currentPrice = stock.currentPrice || 100;
  const executionPrice = orderStyle === 'MARKET' ? currentPrice : parseFloat(targetPrice) || currentPrice;
  const nativeGross = executionPrice * qty;
  const grossUsd = currency === 'INR' ? nativeGross / USD_INR : nativeGross;

  const leverage = (tradeAction === 'BUY' && orderStyle === 'MARKET')
    ? (productType === 'MIS' ? 5 : (productType === 'MTF' ? (stock.mtfLeverage || 4) : 1))
    : 1;
  const marginUsd = grossUsd / leverage;
  const walletUsd = user?.virtualBalance || 0;
  const canAfford = tradeAction === 'BUY' ? walletUsd >= marginUsd : ownedShares >= qty;

  useEffect(() => {
    const t = setTimeout(() => {
      api.get(`/trade/charges-preview?gross=${nativeGross}&side=${tradeAction}&productType=${productType}&currency=${currency}`)
        .then(res => setCharges(res.data?.chargesUsd))
        .catch(() => {});
    }, 180);
    return () => clearTimeout(t);
  }, [nativeGross, tradeAction, productType, currency]);

  const setPercentQty = (pct) => {
    if (tradeAction === 'SELL') {
      setQty(Math.max(1, Math.floor(ownedShares * pct)));
    } else {
      const priceUsd = currency === 'INR' ? executionPrice / USD_INR : executionPrice;
      const perShareMarginUsd = priceUsd / leverage;
      if (perShareMarginUsd > 0) {
        setQty(Math.max(1, Math.floor((walletUsd * pct) / perShareMarginUsd)));
      }
    }
  };

  const handleConfirm = async () => {
    setLoading(true);
    setError('');
    try {
      if (orderStyle === 'MARKET') {
        const endpoint = tradeAction === 'BUY' ? '/trade/buy' : '/trade/sell';
        const { data } = await api.post(endpoint, {
          stockId: stock._id,
          quantity: qty,
          productType: tradeAction === 'BUY' ? productType : 'CNC',
        });
        updateBalanceLocally(data.balance);
        setResult(data);
        setStep('success');
        if (onSuccess) onSuccess(data);
      } else {
        const { data } = await api.post('/trade/limit-order', {
          stockId: stock._id,
          orderType: tradeAction,
          orderStyle,
          targetPrice: parseFloat(targetPrice),
          quantity: qty,
        });
        setResult(data);
        setStep('success');
        if (onSuccess) onSuccess(data);
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.response?.data?.message || 'Trade execution failed.');
      setStep('form');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal-card" style={{ maxWidth: '500px', background: '#13171d', borderColor: 'rgba(255,255,255,0.12)' }}>
        {step === 'success' ? (
          <div style={{ textAlign: 'center', padding: '8px 0' }}>
            <div style={{ fontSize: '3.2rem', marginBottom: '12px' }}>
              {orderStyle === 'MARKET' ? (tradeAction === 'BUY' ? '✅' : '💰') : '⏳'}
            </div>
            <h2 style={{ color: tradeAction === 'BUY' ? '#00d09c' : '#3b82f6', marginBottom: '8px' }}>
              {orderStyle === 'MARKET' ? (tradeAction === 'BUY' ? 'Order Executed!' : 'Sold Successfully!') : `${orderStyle} Order Placed!`}
            </h2>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '16px' }}>{result?.message}</p>
            {result?.balance !== undefined && (
              <div style={{ background: 'rgba(0,208,156,0.08)', border: '1px solid rgba(0,208,156,0.25)', borderRadius: '10px', padding: '14px', marginBottom: '20px' }}>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Updated Wallet Balance</div>
                <div style={{ fontSize: '1.5rem', fontWeight: '800', fontFamily: 'Outfit, sans-serif', color: '#00d09c' }}>
                  {formatMoney(result.balance, 'USD')}
                </div>
              </div>
            )}
            <button className="btn btn-success btn-full" onClick={onClose}>Done</button>
          </div>
        ) : (
          <>
            <div className="modal-header">
              <h2 style={{ fontSize: '1.08rem', fontWeight: '700' }}>
                {step === 'confirm' ? '⚡ Review & Confirm Order' : `${stock.symbol} · Order Ticket`}
              </h2>
              <button className="modal-close" onClick={onClose}>✕</button>
            </div>

            {step === 'form' && (
              <>
                <div style={{ marginBottom: '12px', background: '#191e26', border: '1px solid var(--gw-border)', borderRadius: '10px', padding: '12px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                      {stock.symbol} <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontWeight: 500 }}>· {stock.market || 'US'} · Owned: {ownedShares}</span>
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>{stock.companyName}</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontFamily: 'Outfit,sans-serif', fontWeight: '800', fontSize: '1.15rem' }}>
                      {formatNative(currentPrice, currency)}
                    </div>
                    {currency === 'INR' && <div style={{ fontSize: '0.68rem', color: 'var(--text-secondary)' }}>FX: 1 USD = ₹{USD_INR}</div>}
                  </div>
                </div>

                <div style={{ display: 'flex', border: '1px solid var(--gw-border)', borderRadius: '8px', overflow: 'hidden', marginBottom: '12px' }}>
                  {['BUY', 'SELL'].map(t => (
                    <button key={t} onClick={() => setTradeAction(t)} style={{
                      flex: 1, padding: '10px', border: 'none', cursor: 'pointer', fontWeight: '700', fontSize: '0.88rem',
                      background: tradeAction === t ? (t === 'BUY' ? '#00d09c' : '#eb5b3c') : 'transparent',
                      color: tradeAction === t ? (t === 'BUY' ? '#051510' : '#fff') : 'var(--text-secondary)',
                    }}>{t}</button>
                  ))}
                </div>

                {tradeAction === 'BUY' && orderStyle === 'MARKET' && (
                  <div style={{ display: 'flex', gap: '6px', marginBottom: '12px' }}>
                    {[
                      ['CNC', 'Delivery', '1x Cash'],
                      ['MIS', 'Intraday', '5x Margin'],
                      ['MTF', 'MTF', `${stock.mtfLeverage || 4}x Leverage`],
                    ].map(([val, label, sub]) => (
                      <button key={val} type="button" disabled={val === 'MTF' && stock.mtfEligible === false}
                        onClick={() => setProductType(val)} style={{
                          flex: 1, padding: '7px 4px', borderRadius: '8px', cursor: 'pointer',
                          border: `1px solid ${productType === val ? '#00d09c' : 'var(--gw-border)'}`,
                          background: productType === val ? 'rgba(0,208,156,0.12)' : '#191e26',
                          color: productType === val ? '#00d09c' : 'var(--text-secondary)',
                        }}>
                        <div style={{ fontWeight: 700, fontSize: '0.78rem' }}>{label}</div>
                        <div style={{ fontSize: '0.64rem', opacity: 0.85 }}>{sub}</div>
                      </button>
                    ))}
                  </div>
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '6px', marginBottom: '12px' }}>
                  {[['MARKET', 'Market'], ['LIMIT', 'Limit'], ['STOP_LOSS', 'Stop Loss']].map(([val, label]) => (
                    <button key={val} type="button" onClick={() => setOrderStyle(val)} style={{
                      padding: '7px 6px', borderRadius: '8px', cursor: 'pointer',
                      border: `1px solid ${orderStyle === val ? '#5367ff' : 'var(--gw-border)'}`,
                      background: orderStyle === val ? 'rgba(83,103,255,0.14)' : '#191e26',
                      color: orderStyle === val ? '#93c5fd' : 'var(--text-secondary)',
                      fontWeight: 700, fontSize: '0.78rem',
                    }}>{label}</button>
                  ))}
                </div>

                {orderStyle !== 'MARKET' && (
                  <div style={{ marginBottom: '12px' }}>
                    <label className="form-label">{orderStyle === 'LIMIT' ? 'Target Limit Price' : 'Stop Trigger Price'} ({currency})</label>
                    <input type="number" step="0.01" value={targetPrice} onChange={e => setTargetPrice(e.target.value)} className="form-input" />
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                  <label className="form-label" style={{ marginBottom: 0 }}>Quantity (Shares)</label>
                  <div style={{ display: 'flex', gap: '4px' }}>
                    {[0.25, 0.5, 0.75, 1].map(p => (
                      <button key={p} type="button" className="filter-chip" style={{ padding: '2px 7px', fontSize: '0.68rem' }} onClick={() => setPercentQty(p)}>
                        {p === 1 ? 'MAX' : `${p * 100}%`}
                      </button>
                    ))}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', marginBottom: '12px', gap: '8px' }}>
                  <button className="btn btn-outline btn-sm" style={{ width: '44px', height: '42px', fontSize: '1.2rem' }} onClick={() => setQty(q => Math.max(1, q - 1))}>−</button>
                  <input type="number" min="1" value={qty} onChange={e => setQty(Math.max(1, parseInt(e.target.value) || 1))}
                    style={{ flex: 1, textAlign: 'center', fontWeight: 700, fontSize: '1.15rem', background: '#191e26', border: '1px solid var(--gw-border)', borderRadius: '8px', padding: '9px', color: '#fff' }} />
                  <button className="btn btn-outline btn-sm" style={{ width: '44px', height: '42px', fontSize: '1.2rem' }} onClick={() => setQty(q => q + 1)}>+</button>
                </div>

                <div style={{ background: '#191e26', border: '1px solid var(--gw-border)', borderRadius: '10px', padding: '12px', marginBottom: '14px', fontSize: '0.8rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                    <span className="text-gw-muted">Order Value</span>
                    <strong>{formatNative(nativeGross, currency)}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px', color: '#00d09c' }}>
                    <span>{leverage > 1 ? `Margin Required (${leverage}x ${productType})` : 'Cash Required'}</span>
                    <strong>{formatMoney(marginUsd, 'USD')}</strong>
                  </div>
                  {charges && (
                    <div style={{ borderTop: '1px solid var(--gw-border)', paddingTop: '6px', marginTop: '6px', fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2px 12px' }}>
                      <span>Brokerage: {formatMoney(charges.brokerage, 'USD')}</span>
                      <span style={{ textAlign: 'right' }}>STT: {formatMoney(charges.stt, 'USD')}</span>
                      <span>Exch/Stamp: {formatMoney(charges.exchangeFee + charges.stampDuty, 'USD')}</span>
                      <span style={{ textAlign: 'right' }}>GST (18%): {formatMoney(charges.gst, 'USD')}</span>
                    </div>
                  )}
                </div>

                {!canAfford && (
                  <div className="alert alert-error" style={{ marginBottom: '12px' }}>
                    {tradeAction === 'BUY'
                      ? `Insufficient balance (${formatMoney(walletUsd, 'USD')}).`
                      : `Insufficient shares (you own ${ownedShares}).`}
                  </div>
                )}
                {error && <div className="alert alert-error" style={{ marginBottom: '12px' }}>{error}</div>}

                <div style={{ display: 'flex', gap: '10px' }}>
                  <button className="btn btn-outline" style={{ flex: 1 }} onClick={onClose}>Cancel</button>
                  <button className={`btn ${tradeAction === 'BUY' ? 'btn-success' : 'btn-danger'}`} style={{ flex: 2 }}
                    onClick={() => setStep('confirm')} disabled={!canAfford}>
                    Review Order →
                  </button>
                </div>
              </>
            )}

            {step === 'confirm' && (
              <>
                <div style={{ background: '#191e26', borderRadius: '10px', padding: '14px', marginBottom: '16px' }}>
                  {[
                    ['Mode', `${orderStyle} · ${tradeAction} · ${productType}`],
                    ['Stock', `${stock.symbol} (${currency})`],
                    ['Qty × Price', `${qty} × ${formatNative(executionPrice, currency)}`],
                    ['Margin Needed', formatMoney(marginUsd, 'USD')],
                    ['Est. Statutory Fees', charges ? formatMoney(charges.total, 'USD') : '—'],
                  ].map(([k, v]) => (
                    <div key={k} style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderBottom: '1px solid var(--gw-border)', fontSize: '0.86rem' }}>
                      <span className="text-gw-muted">{k}</span>
                      <strong>{v}</strong>
                    </div>
                  ))}
                </div>
                {error && <div className="alert alert-error" style={{ marginBottom: '12px' }}>{error}</div>}
                <div style={{ display: 'flex', gap: '10px' }}>
                  <button className="btn btn-outline" style={{ flex: 1 }} onClick={() => setStep('form')}>← Back</button>
                  <button className={`btn ${tradeAction === 'BUY' ? 'btn-success' : 'btn-danger'}`} style={{ flex: 2 }} onClick={handleConfirm} disabled={loading}>
                    {loading ? 'Executing...' : `Confirm ${tradeAction}`}
                  </button>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default TradeModal;
