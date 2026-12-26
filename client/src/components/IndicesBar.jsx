import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/axiosClient';
import useLivePrices from '../hooks/useLivePrices';

const IndicesBar = ({ symbols = ['NIFTY50', 'SENSEX', 'BANKNIFTY', 'MIDCPNIFTY'], compact = false }) => {
  const [list, setList] = useState([]);
  const { indices: liveMap } = useLivePrices();
  const navigate = useNavigate();

  useEffect(() => {
    api.get('/indices')
      .then(res => setList(res.data || []))
      .catch(() => {});
  }, []);

  const items = symbols
    .map(sym => {
      const base = list.find(i => i.symbol === sym);
      const live = liveMap[sym];
      if (!base && !live) return null;
      return { ...(base || {}), ...(live || {}) };
    })
    .filter(Boolean);

  if (items.length === 0) return null;

  return (
    <div className={`indices-bar ${compact ? 'compact' : ''}`}>
      {items.map(idx => {
        const isGain = (idx.change ?? 0) >= 0;
        return (
          <div
            key={idx.symbol}
            className="index-pill-card"
            onClick={() => navigate(`/fno?symbol=${idx.symbol}`)}
            title={`Open ${idx.name} Option Chain`}
          >
            <div className="index-pill-name">{idx.name}</div>
            <div className="index-pill-row">
              <span className="index-pill-price">
                {Number(idx.price || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
              <span className={`index-pill-chg ${isGain ? 'gain' : 'loss'}`}>
                {isGain ? '+' : ''}{Number(idx.change || 0).toFixed(2)} ({isGain ? '+' : ''}{Number(idx.pctChange || 0).toFixed(2)}%)
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default IndicesBar;
