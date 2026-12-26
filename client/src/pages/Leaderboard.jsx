import React, { useEffect, useState, useContext } from 'react';
import api from '../api/axiosClient';
import { CurrencyContext } from '../context/CurrencyContext';
import LoadingSpinner from '../components/LoadingSpinner';

const Leaderboard = () => {
  const [leaders, setLeaders] = useState([]);
  const [loading, setLoading] = useState(true);
  const { formatMoney } = useContext(CurrencyContext);

  useEffect(() => {
    api.get('/market/leaderboard')
      .then(res => setLeaders(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const medals = ['🥇', '🥈', '🥉'];

  return (
    <div className="page-wrapper">
      <div className="container">
        <div className="page-header">
          <h1 className="page-title">🏆 <span>Leaderboard</span></h1>
          <p className="page-subtitle">Top traders ranked by unified cross-asset net worth (Stocks + MFs + Bonds + Cash − Loans)</p>
        </div>

        {loading ? (
          <LoadingSpinner text="Loading rankings..." />
        ) : leaders.length === 0 ? (
          <div className="card empty-state">
            <div className="empty-state-icon">🏆</div>
            <p>No traders yet. Register and start trading!</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Trader</th>
                  <th>Invested Assets</th>
                  <th>Cash Balance</th>
                  <th>Loan Debt</th>
                  <th>Total Net Worth</th>
                  <th>Return vs Start</th>
                </tr>
              </thead>
              <tbody>
                {leaders.map(u => {
                  const isPositive = u.returnPct >= 0;
                  return (
                    <tr key={u._id} style={u.rank <= 3 ? { background: 'rgba(245,158,11,0.04)' } : {}}>
                      <td><span style={{ fontSize: '1.3rem' }}>{medals[u.rank - 1] || `#${u.rank}`}</span></td>
                      <td className="td-primary">{u.name}</td>
                      <td>{formatMoney(u.holdingsValue, 'USD')}</td>
                      <td className="text-cyan">{formatMoney(u.cashBalance, 'USD')}</td>
                      <td style={{ color: (u.debtValue || 0) > 0 ? 'var(--gw-red)' : 'var(--text-muted)' }}>
                        {formatMoney(u.debtValue || 0, 'USD')}
                      </td>
                      <td>
                        <strong style={{ fontFamily: 'Outfit,sans-serif', fontSize: '1rem', color: '#fff' }}>
                          {formatMoney(u.totalValue, 'USD')}
                        </strong>
                      </td>
                      <td>
                        <span className={`badge ${isPositive ? 'badge-gain' : 'badge-loss'}`}>
                          {isPositive ? '▲' : '▼'} {Math.abs(u.returnPct).toFixed(2)}%
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default Leaderboard;
