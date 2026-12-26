import React, { useEffect, useState } from 'react';
import api from '../api/axiosClient';

const ServerVersionBanner = () => {
  const [outdated, setOutdated] = useState(false);

  useEffect(() => {
    api.get('/health')
      .then(res => {
        if (res.data?.apiVersion !== '3.0.0') setOutdated(true);
      })
      .catch(() => setOutdated(true));
  }, []);

  if (!outdated) return null;

  return (
    <div style={{
      background: 'rgba(235,91,60,0.14)',
      borderBottom: '1px solid rgba(235,91,60,0.45)',
      color: '#fecaca',
      padding: '10px 18px',
      fontSize: '0.84rem',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      gap: '10px',
      flexWrap: 'wrap',
      textAlign: 'center',
    }}>
      <strong>⚠ Backend Restart Needed:</strong>
      <span>
        An older backend server (without Mutual Funds, F&amp;O, Bonds, IPOs &amp; 75+ companies) is currently running on port 5000.
        Stop it and restart <code style={{ background: 'rgba(0,0,0,0.35)', padding: '2px 6px', borderRadius: '4px' }}>python server_py/run.py</code> (or <code style={{ background: 'rgba(0,0,0,0.35)', padding: '2px 6px', borderRadius: '4px' }}>npm run dev</code>), then refresh this page.
      </span>
    </div>
  );
};

export default ServerVersionBanner;
