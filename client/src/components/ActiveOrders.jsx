import React, { useEffect, useState, useContext } from 'react';
import api from '../api/axiosClient';
import { CurrencyContext } from '../context/CurrencyContext';

const ActiveOrders = ({ onOrderCancelled }) => {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cancellingId, setCancellingId] = useState(null);
  const { formatNative } = useContext(CurrencyContext);

  const fetchOrders = async () => {
    try {
      const { data } = await api.get('/trade/orders');
      setOrders(data);
    } catch (err) {
      console.error('Failed to fetch orders:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
    const interval = setInterval(fetchOrders, 8000);
    return () => clearInterval(interval);
  }, []);

  const handleCancel = async (orderId) => {
    setCancellingId(orderId);
    try {
      await api.delete(`/trade/orders/${orderId}`);
      await fetchOrders();
      if (onOrderCancelled) onOrderCancelled();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to cancel order');
    } finally {
      setCancellingId(null);
    }
  };

  if (loading) {
    return <div style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)' }}>Loading active orders...</div>;
  }

  if (orders.length === 0) {
    return (
      <div className="gw-summary-card" style={{ padding: '28px', textAlign: 'center' }}>
        <div style={{ fontSize: '2rem', marginBottom: '8px' }}>📋</div>
        <p>No active limit or stop-loss orders.</p>
        <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '6px' }}>
          Open the Trade Desk on any stock and choose "Limit" or "Stop Loss" to set automated triggers.
        </div>
      </div>
    );
  }

  return (
    <div className="table-wrapper">
      <table>
        <thead>
          <tr>
            <th>Placed At</th>
            <th>Asset</th>
            <th>Type</th>
            <th>Style</th>
            <th>Qty</th>
            <th>Target Price</th>
            <th>Status</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {orders.map(o => {
            const isPending = o.status === 'PENDING';
            const isFilled = o.status === 'FILLED';
            const isRejected = o.status === 'REJECTED';
            return (
              <tr key={o._id}>
                <td className="text-xs text-muted-custom">
                  {new Date(o.createdAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                </td>
                <td>
                  <span className="stock-symbol">{o.symbol}</span>
                  <span style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginLeft: '6px' }}>{o.companyName}</span>
                </td>
                <td>
                  <span className={`badge ${o.orderType === 'BUY' ? 'badge-gain' : 'badge-loss'}`}>
                    {o.orderType === 'BUY' ? '▲' : '▼'} {o.orderType}
                  </span>
                </td>
                <td style={{ fontSize: '0.82rem', fontWeight: '600', color: 'var(--accent-cyan)' }}>
                  {o.orderStyle}
                </td>
                <td style={{ fontWeight: '700' }}>{o.quantity}</td>
                <td style={{ fontWeight: '700', fontFamily: 'Outfit,sans-serif' }}>
                  {formatNative(o.targetPrice, o.currency || 'USD')}
                </td>
                <td title={o.rejectReason || ''}>
                  <span style={{
                    fontSize: '0.73rem', fontWeight: '700', padding: '3px 8px', borderRadius: '12px',
                    background: isPending ? 'rgba(245,158,11,0.12)' : (isFilled ? 'rgba(0,208,156,0.14)' : (isRejected ? 'rgba(235,91,60,0.14)' : 'rgba(148,163,184,0.12)')),
                    color: isPending ? '#f59e0b' : (isFilled ? '#00d09c' : (isRejected ? '#eb5b3c' : '#94a3b8'))
                  }}>
                    {isPending ? '⏳ PENDING' : (isFilled ? '✓ FILLED' : (isRejected ? '✕ REJECTED' : o.status))}
                  </span>
                  {o.rejectReason && (
                    <div style={{ fontSize: '0.68rem', color: '#eb5b3c', marginTop: '2px' }}>{o.rejectReason}</div>
                  )}
                </td>
                <td>
                  {isPending ? (
                    <button
                      className="btn btn-outline btn-sm"
                      style={{ fontSize: '0.75rem', padding: '4px 8px', borderColor: 'rgba(235,91,60,0.4)', color: 'var(--gw-red)' }}
                      onClick={() => handleCancel(o._id)}
                      disabled={cancellingId === o._id}
                    >
                      {cancellingId === o._id ? '...' : 'Cancel'}
                    </button>
                  ) : (
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>—</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
};

export default ActiveOrders;
