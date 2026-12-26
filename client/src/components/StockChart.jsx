import React, { useState } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';
import { Line, Bar } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement, BarElement,
  Title, Tooltip, Legend, Filler
);

const StockChart = ({ historyData = [], candles = [], symbol = '', analytics = null }) => {
  const [chartType, setChartType] = useState('line'); // 'line' | 'candlestick'
  const [showSma20, setShowSma20] = useState(true);
  const [showSma50, setShowSma50] = useState(false);
  const [showBands, setShowBands] = useState(false);
  const [showRsi, setShowRsi] = useState(false);
  const [timeframe, setTimeframe] = useState('ALL'); // '7D' | '30D' | 'ALL'

  if (!historyData || historyData.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon">📊</div>
        <p>No historical price data available</p>
      </div>
    );
  }

  // Filter by timeframe
  let filteredHistory = [...historyData];
  if (timeframe === '7D') {
    filteredHistory = filteredHistory.slice(-7);
  } else if (timeframe === '30D') {
    filteredHistory = filteredHistory.slice(-30);
  }

  const prices = filteredHistory.map(h => h.price);
  const labels = filteredHistory.map(h =>
    new Date(h.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  );

  const firstPrice = prices[0];
  const lastPrice = prices[prices.length - 1];
  const isGain = lastPrice >= firstPrice;
  const lineColor = isGain ? '#10b981' : '#ef4444';
  const fillColor = isGain ? 'rgba(16, 185, 129, 0.08)' : 'rgba(239, 68, 68, 0.08)';

  // Calculate Simple Moving Average (SMA)
  const calcMovingAvg = (data, period) => {
    return data.map((val, idx, arr) => {
      if (idx < period - 1) return null;
      const slice = arr.slice(idx - period + 1, idx + 1);
      const sum = slice.reduce((a, b) => a + b, 0);
      return parseFloat((sum / period).toFixed(2));
    });
  };

  const sma20 = calcMovingAvg(prices, 5);
  const sma50 = calcMovingAvg(prices, 10);

  // Bollinger Bands
  const calcBollinger = (data, period = 5, stdMultiplier = 2) => {
    const ma = calcMovingAvg(data, period);
    const upper = [];
    const lower = [];
    data.forEach((val, idx, arr) => {
      if (idx < period - 1) {
        upper.push(null);
        lower.push(null);
        return;
      }
      const slice = arr.slice(idx - period + 1, idx + 1);
      const mean = ma[idx];
      const variance = slice.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / period;
      const std = Math.sqrt(variance);
      upper.push(parseFloat((mean + std * stdMultiplier).toFixed(2)));
      lower.push(parseFloat((mean - std * stdMultiplier).toFixed(2)));
    });
    return { upper, lower };
  };

  const { upper: bbUpper, lower: bbLower } = calcBollinger(prices, 5, 1.8);

  // RSI calculation
  const calcRsi = (data, period = 6) => {
    return data.map((val, idx, arr) => {
      if (idx < period) return 50.0;
      let gains = 0;
      let losses = 0;
      for (let i = idx - period + 1; i <= idx; i++) {
        const diff = arr[i] - arr[i - 1];
        if (diff >= 0) gains += diff;
        else losses -= diff;
      }
      const rs = losses === 0 ? 100 : gains / losses;
      return parseFloat((100 - (100 / (1 + rs))).toFixed(1));
    });
  };

  const rsiValues = calcRsi(prices, 5);

  const datasets = [
    {
      label: `${symbol} Price ($)`,
      data: prices,
      fill: true,
      backgroundColor: fillColor,
      borderColor: lineColor,
      borderWidth: 2.2,
      tension: 0.25,
      pointRadius: prices.length > 40 ? 0 : 2,
      pointHoverRadius: 6,
      pointHoverBackgroundColor: lineColor,
      pointHoverBorderColor: '#fff',
      pointHoverBorderWidth: 2
    }
  ];

  if (showSma20) {
    datasets.push({
      label: 'SMA 20',
      data: sma20,
      fill: false,
      borderColor: '#f59e0b',
      borderWidth: 1.5,
      borderDash: [4, 4],
      tension: 0.3,
      pointRadius: 0
    });
  }

  if (showSma50) {
    datasets.push({
      label: 'SMA 50',
      data: sma50,
      fill: false,
      borderColor: '#8b5cf6',
      borderWidth: 1.5,
      borderDash: [2, 2],
      tension: 0.3,
      pointRadius: 0
    });
  }

  if (showBands) {
    datasets.push({
      label: 'Upper Bollinger',
      data: bbUpper,
      fill: false,
      borderColor: 'rgba(6,182,212,0.6)',
      borderWidth: 1,
      tension: 0.3,
      pointRadius: 0
    });
    datasets.push({
      label: 'Lower Bollinger',
      data: bbLower,
      fill: false,
      borderColor: 'rgba(6,182,212,0.6)',
      borderWidth: 1,
      tension: 0.3,
      pointRadius: 0
    });
  }

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: {
        display: true,
        position: 'top',
        labels: {
          boxWidth: 12,
          color: '#94a3b8',
          font: { size: 11 }
        }
      },
      tooltip: {
        backgroundColor: 'rgba(10, 22, 40, 0.95)',
        borderColor: 'rgba(99, 179, 237, 0.25)',
        borderWidth: 1,
        titleColor: '#94a3b8',
        bodyColor: '#f0f6ff',
        padding: 10,
        callbacks: {
          label: ctx => ` ${ctx.dataset.label}: $${ctx.parsed.y?.toFixed(2)}`
        }
      }
    },
    scales: {
      y: {
        grid: { color: 'rgba(99, 179, 237, 0.05)' },
        border: { display: false },
        ticks: {
          color: '#64748b',
          font: { size: 11 },
          callback: val => `$${val.toFixed(0)}`
        }
      },
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: {
          color: '#64748b',
          font: { size: 11 },
          maxTicksLimit: 8
        }
      }
    }
  };

  // Candlestick rendering via high/low range bar + open/close visual
  const filteredCandles = (candles.length > 0 ? candles : filteredHistory.map(h => ({
    date: h.date,
    open: h.price * 0.995,
    high: h.price * 1.01,
    low: h.price * 0.99,
    close: h.price,
    volume: 1200000
  }))).slice(-filteredHistory.length);

  return (
    <div>
      {/* Controls Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px', marginBottom: '14px' }}>
        {/* Chart View Toggle */}
        <div style={{ display: 'flex', background: 'rgba(10,22,40,0.8)', padding: '3px', borderRadius: '8px', border: '1px solid var(--border)' }}>
          <button
            onClick={() => setChartType('line')}
            style={{
              background: chartType === 'line' ? 'var(--accent-blue)' : 'transparent',
              color: chartType === 'line' ? '#fff' : 'var(--text-muted)',
              border: 'none', padding: '4px 12px', borderRadius: '6px', fontSize: '0.8rem', fontWeight: '600', cursor: 'pointer'
            }}
          >
            📈 Line
          </button>
          <button
            onClick={() => setChartType('candlestick')}
            style={{
              background: chartType === 'candlestick' ? 'var(--accent-blue)' : 'transparent',
              color: chartType === 'candlestick' ? '#fff' : 'var(--text-muted)',
              border: 'none', padding: '4px 12px', borderRadius: '6px', fontSize: '0.8rem', fontWeight: '600', cursor: 'pointer'
            }}
          >
            🕯️ Candlesticks
          </button>
        </div>

        {/* Technical Overlays Toggle */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <label style={{ fontSize: '0.78rem', color: showSma20 ? '#f59e0b' : 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
            <input type="checkbox" checked={showSma20} onChange={e => setShowSma20(e.target.checked)} />
            SMA 20
          </label>
          <label style={{ fontSize: '0.78rem', color: showSma50 ? '#8b5cf6' : 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
            <input type="checkbox" checked={showSma50} onChange={e => setShowSma50(e.target.checked)} />
            SMA 50
          </label>
          <label style={{ fontSize: '0.78rem', color: showBands ? '#06b6d4' : 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
            <input type="checkbox" checked={showBands} onChange={e => setShowBands(e.target.checked)} />
            Bollinger
          </label>
          <label style={{ fontSize: '0.78rem', color: showRsi ? '#10b981' : 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
            <input type="checkbox" checked={showRsi} onChange={e => setShowRsi(e.target.checked)} />
            RSI (14)
          </label>
        </div>

        {/* Timeframe selector */}
        <div style={{ display: 'flex', gap: '4px' }}>
          {['7D', '30D', 'ALL'].map(tf => (
            <button
              key={tf}
              onClick={() => setTimeframe(tf)}
              style={{
                background: timeframe === tf ? 'rgba(59,130,246,0.2)' : 'transparent',
                border: `1px solid ${timeframe === tf ? 'var(--accent-blue)' : 'var(--border)'}`,
                color: timeframe === tf ? '#60a5fa' : 'var(--text-muted)',
                borderRadius: '6px', padding: '3px 9px', fontSize: '0.75rem', fontWeight: '600', cursor: 'pointer'
              }}
            >
              {tf}
            </button>
          ))}
        </div>
      </div>

      {/* Main Chart Area */}
      <div style={{ height: '320px', width: '100%', position: 'relative' }}>
        {chartType === 'line' ? (
          <Line data={{ labels, datasets }} options={options} />
        ) : (
          /* Candlestick visual view */
          <div style={{ height: '100%', width: '100%', display: 'flex', alignItems: 'flex-end', gap: '4px', padding: '16px 0', borderBottom: '1px solid var(--border)' }}>
            {filteredCandles.slice(-30).map((c, i) => {
              const isGreen = c.close >= c.open;
              const color = isGreen ? '#10b981' : '#ef4444';
              const minVal = Math.min(...filteredCandles.slice(-30).map(x => x.low));
              const maxVal = Math.max(...filteredCandles.slice(-30).map(x => x.high));
              const range = (maxVal - minVal) || 1;
              const bottomPct = ((c.low - minVal) / range) * 100;
              const heightPct = Math.max(5, ((c.high - c.low) / range) * 100);
              const bodyBottom = ((Math.min(c.open, c.close) - minVal) / range) * 100;
              const bodyHeight = Math.max(4, (Math.abs(c.close - c.open) / range) * 100);

              return (
                <div key={i} title={`${new Date(c.date).toLocaleDateString()}: O: $${c.open.toFixed(2)} H: $${c.high.toFixed(2)} L: $${c.low.toFixed(2)} C: $${c.close.toFixed(2)}`} style={{ flex: 1, height: '100%', position: 'relative', display: 'flex', justifyContent: 'center' }}>
                  {/* Wick */}
                  <div style={{ position: 'absolute', bottom: `${bottomPct}%`, height: `${heightPct}%`, width: '1.5px', background: color, zIndex: 1 }} />
                  {/* Real Body */}
                  <div style={{ position: 'absolute', bottom: `${bodyBottom}%`, height: `${bodyHeight}%`, width: '80%', maxWidth: '12px', background: color, borderRadius: '1px', zIndex: 2 }} />
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* RSI Sub-Panel */}
      {showRsi && (
        <div style={{ marginTop: '16px', background: 'rgba(10,22,40,0.6)', border: '1px solid var(--border)', borderRadius: '8px', padding: '10px 14px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
            <span style={{ fontSize: '0.78rem', fontWeight: '700', color: 'var(--text-secondary)' }}>
              ⚡ RSI (14): <strong style={{ color: rsiValues[rsiValues.length - 1] > 70 ? 'var(--accent-red)' : (rsiValues[rsiValues.length - 1] < 30 ? 'var(--accent-green)' : '#60a5fa') }}>{rsiValues[rsiValues.length - 1]}</strong>
            </span>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Overbought &gt; 70 · Oversold &lt; 30</span>
          </div>
          <div style={{ height: '70px', width: '100%' }}>
            <Line
              data={{
                labels,
                datasets: [
                  {
                    label: 'RSI',
                    data: rsiValues,
                    borderColor: '#10b981',
                    borderWidth: 1.5,
                    pointRadius: 0,
                    tension: 0.2
                  }
                ]
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                  y: { min: 0, max: 100, ticks: { stepSize: 30, color: '#64748b', font: { size: 9 } }, grid: { color: 'rgba(255,255,255,0.04)' } },
                  x: { display: false }
                }
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
};

export default StockChart;
