import React from 'react';

const AnalystRatings = ({ analytics, currentPrice }) => {
  if (!analytics || !analytics.analyst) return null;
  const { analyst, rsi, rsi_signal, trend_signal } = analytics;
  const { buy_pct, hold_pct, sell_pct, consensus, price_targets } = analyst;

  return (
    <div style={{ background: 'rgba(10,22,40,0.7)', border: '1px solid var(--border)', borderRadius: '12px', padding: '16px', marginBottom: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <h4 style={{ fontSize: '0.85rem', fontWeight: '700', textTransform: 'uppercase', letterSpacing: '0.5px', color: 'var(--text-secondary)' }}>
          🎯 Wall St & AI Consensus
        </h4>
        <span className="badge badge-gain" style={{ fontSize: '0.78rem', padding: '3px 10px' }}>
          {consensus}
        </span>
      </div>

      {/* Consensus Ratio Bar */}
      <div style={{ marginBottom: '14px' }}>
        <div style={{ display: 'flex', height: '10px', borderRadius: '5px', overflow: 'hidden', marginBottom: '6px' }}>
          <div style={{ width: `${buy_pct}%`, background: 'var(--accent-green)' }} title={`Buy: ${buy_pct}%`} />
          <div style={{ width: `${hold_pct}%`, background: '#f59e0b' }} title={`Hold: ${hold_pct}%`} />
          <div style={{ width: `${sell_pct}%`, background: 'var(--accent-red)' }} title={`Sell: ${sell_pct}%`} />
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
          <span style={{ color: 'var(--accent-green)' }}>● {buy_pct}% Buy</span>
          <span style={{ color: '#f59e0b' }}>● {hold_pct}% Hold</span>
          <span style={{ color: 'var(--accent-red)' }}>● {sell_pct}% Sell</span>
        </div>
      </div>

      {/* Price Target Range */}
      <div style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid var(--border)', borderRadius: '8px', padding: '12px', marginBottom: '12px' }}>
        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' }}>
          12-Month Price Targets
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', textAlign: 'center', gap: '8px' }}>
          <div>
            <div style={{ fontSize: '0.7rem', color: 'var(--accent-red)' }}>Bear Low</div>
            <div style={{ fontSize: '0.95rem', fontWeight: '700', color: 'var(--text-primary)' }}>${price_targets?.low}</div>
          </div>
          <div style={{ borderLeft: '1px solid var(--border)', borderRight: '1px solid var(--border)' }}>
            <div style={{ fontSize: '0.7rem', color: 'var(--accent-cyan)' }}>Median Target</div>
            <div style={{ fontSize: '1.05rem', fontWeight: '800', color: 'var(--accent-cyan)' }}>${price_targets?.median}</div>
          </div>
          <div>
            <div style={{ fontSize: '0.7rem', color: 'var(--accent-green)' }}>Bull High</div>
            <div style={{ fontSize: '0.95rem', fontWeight: '700', color: 'var(--text-primary)' }}>${price_targets?.high}</div>
          </div>
        </div>
      </div>

      {/* AI Quantitative Summary */}
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: '130px', background: 'rgba(59,130,246,0.06)', border: '1px solid rgba(59,130,246,0.15)', borderRadius: '6px', padding: '8px 10px' }}>
          <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>RSI Indicator</div>
          <div style={{ fontSize: '0.8rem', fontWeight: '700', color: '#60a5fa' }}>{rsi} ({rsi_signal})</div>
        </div>
        <div style={{ flex: 1, minWidth: '130px', background: 'rgba(16,185,129,0.06)', border: '1px solid rgba(16,185,129,0.15)', borderRadius: '6px', padding: '8px 10px' }}>
          <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Trend Momentum</div>
          <div style={{ fontSize: '0.8rem', fontWeight: '700', color: 'var(--accent-green)' }}>{trend_signal}</div>
        </div>
      </div>
    </div>
  );
};

export default AnalystRatings;
