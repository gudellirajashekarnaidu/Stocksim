import React, { useEffect, useState, useContext } from 'react';
import api from '../api/axiosClient';
import { CurrencyContext } from '../context/CurrencyContext';

const OrderBook = ({ stockId, currentPrice, currency = 'USD' }) => {
  const [book, setBook] = useState(null);
  const [loading, setLoading] = useState(true);
  const { formatNative } = useContext(CurrencyContext);
  const sym = currency === 'INR' ? '₹' : '$';

  const fetchBook = async () => {
    if (!stockId) return;
    try {
      const { data } = await api.get(`/stocks/${stockId}/orderbook`);
      setBook(data);
    } catch (err) {
      console.error('Orderbook error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBook();
    const interval = setInterval(fetchBook, 6000);
    return () => clearInterval(interval);
  }, [stockId, currentPrice]);

  if (loading && !book) {
    return <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', padding: '12px', textAlign: 'center' }}>Loading Depth...</div>;
  }

  if (!book) return null;

  return (
    <div style={{ background: '#13171d', border: '1px solid var(--gw-border)', borderRadius: '12px', padding: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <h4 style={{ fontSize: '0.82rem', fontWeight: '700', textTransform: 'uppercase', letterSpacing: '0.5px', color: 'var(--text-secondary)' }}>
          📊 Level 2 Order Book
        </h4>
        <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
          Spread: <strong style={{ color: 'var(--gw-green)' }}>{formatNative(book.spread, currency)}</strong> ({book.spreadPct}%)
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase', paddingBottom: '6px', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
        <span>Price ({sym})</span>
        <span style={{ textAlign: 'center' }}>Size</span>
        <span style={{ textAlign: 'right' }}>Total</span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '3px', margin: '8px 0' }}>
        {book.asks?.slice(0, 4).reverse().map((ask, i) => (
          <div key={i} style={{ position: 'relative', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', fontSize: '0.78rem', padding: '3px 0' }}>
            <div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: `${ask.depthPct}%`, background: 'rgba(235, 91, 60, 0.14)', borderRadius: '3px', zIndex: 0 }} />
            <span style={{ color: 'var(--gw-red)', fontWeight: '600', zIndex: 1 }}>{formatNative(ask.price, currency)}</span>
            <span style={{ textAlign: 'center', color: 'var(--text-secondary)', zIndex: 1 }}>{ask.quantity?.toLocaleString()}</span>
            <span style={{ textAlign: 'right', color: 'var(--text-muted)', zIndex: 1 }}>{ask.total?.toLocaleString()}</span>
          </div>
        ))}
      </div>

      <div style={{ background: 'rgba(83,103,255,0.1)', border: '1px dashed rgba(83,103,255,0.35)', borderRadius: '6px', padding: '6px 10px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', margin: '6px 0' }}>
        <span style={{ fontSize: '0.74rem', fontWeight: '700', color: '#93c5fd' }}>Market Mid</span>
        <span style={{ fontFamily: 'Outfit,sans-serif', fontSize: '0.98rem', fontWeight: '800', color: '#fff' }}>
          {formatNative(currentPrice, currency)}
        </span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '3px', margin: '8px 0' }}>
        {book.bids?.slice(0, 4).map((bid, i) => (
          <div key={i} style={{ position: 'relative', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', fontSize: '0.78rem', padding: '3px 0' }}>
            <div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: `${bid.depthPct}%`, background: 'rgba(0, 208, 156, 0.14)', borderRadius: '3px', zIndex: 0 }} />
            <span style={{ color: 'var(--gw-green)', fontWeight: '600', zIndex: 1 }}>{formatNative(bid.price, currency)}</span>
            <span style={{ textAlign: 'center', color: 'var(--text-secondary)', zIndex: 1 }}>{bid.quantity?.toLocaleString()}</span>
            <span style={{ textAlign: 'right', color: 'var(--text-muted)', zIndex: 1 }}>{bid.total?.toLocaleString()}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

export default OrderBook;
