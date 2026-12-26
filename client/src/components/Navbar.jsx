import React, { useContext, useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { AuthContext } from '../context/AuthContext';
import { CurrencyContext } from '../context/CurrencyContext';
import api from '../api/axiosClient';

const Navbar = () => {
  const { user, logout } = useContext(AuthContext);
  const { displayCurrency, toggleCurrency, hideBalances, toggleHideBalances, formatMoney } = useContext(CurrencyContext);
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifs, setNotifs] = useState([]);
  const [unread, setUnread] = useState(0);

  // Global Omnibox Search
  const [q, setQ] = useState('');
  const [searchRes, setSearchRes] = useState(null);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    if (q.trim().length < 2) { setSearchRes(null); return; }
    const t = setTimeout(() => {
      api.get(`/search?q=${encodeURIComponent(q.trim())}`)
        .then(res => { setSearchRes(res.data); setSearchOpen(true); })
        .catch(() => {});
    }, 200);
    return () => clearTimeout(t);
  }, [q]);

  const loadNotifications = () => {
    if (!user) return;
    api.get('/notifications').then(res => {
      setNotifs(res.data.notifications || []);
      setUnread(res.data.unreadCount || 0);
    }).catch(() => {});
  };

  useEffect(() => { loadNotifications(); }, [user?._id]);

  const handleMarkAllRead = async () => {
    try {
      await api.post('/notifications/read-all');
      setUnread(0);
      setNotifs(prev => prev.map(n => ({ ...n, read: true })));
    } catch {}
  };

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const navLink = ({ isActive }) => `nav-link${isActive ? ' active' : ''}`;
  const closeSearch = () => { setSearchOpen(false); setQ(''); };

  return (
    <>
      <nav className="navbar">
        <div className="container" style={{ gap: '12px' }}>
          <Link to={user ? '/market' : '/'} className="navbar-brand" style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
            <span style={{
              width: '26px', height: '26px', borderRadius: '50%',
              background: 'linear-gradient(135deg, #5367ff 0%, #00d09c 100%)',
              display: 'inline-block', boxShadow: '0 0 10px rgba(0,208,156,0.35)'
            }} />
            <span>Stock<span style={{ color: '#00d09c', WebkitTextFillColor: '#00d09c' }}>Sim</span></span>
          </Link>

          <ul className="navbar-links">
            <li><NavLink to="/market" className={navLink}>Stocks</NavLink></li>
            <li><NavLink to="/fno" className={navLink}>F&amp;O</NavLink></li>
            <li><NavLink to="/mutual-funds" className={navLink}>Mutual Funds</NavLink></li>
            <li><NavLink to="/loans" className={navLink}>Loans</NavLink></li>
            <li><NavLink to="/leaderboard" className={navLink}>Leaders</NavLink></li>
            {user && (
              <>
                <li><NavLink to="/portfolio" className={navLink}>Portfolio</NavLink></li>
                {user.role === 'ADMIN' && (
                  <li>
                    <NavLink to="/admin" className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`} style={{ color: '#f59e0b' }}>Admin</NavLink>
                  </li>
                )}
              </>
            )}
          </ul>

          {/* Global Omnibox Search */}
          <div style={{ position: 'relative', flex: '1 1 180px', maxWidth: '240px', minWidth: '120px' }}>
            <input
              type="text"
              placeholder="Search stocks, MFs, IPO..."
              value={q}
              onChange={e => setQ(e.target.value)}
              onFocus={() => searchRes && setSearchOpen(true)}
              onBlur={() => setTimeout(() => setSearchOpen(false), 180)}
              style={{
                width: '100%', padding: '7px 12px', borderRadius: '20px',
                background: '#191e26', border: '1px solid var(--gw-border)', color: '#fff',
                fontSize: '0.8rem', outline: 'none',
              }}
            />
            {searchOpen && searchRes && (
              <div className="notif-dropdown" style={{ left: 0, right: 'auto', width: '320px' }}>
                {searchRes.stocks?.length > 0 && (
                  <>
                    <div className="text-gw-muted" style={{ fontSize: '0.68rem', fontWeight: 700, padding: '4px 6px' }}>STOCKS &amp; ETFs</div>
                    {searchRes.stocks.map(s => (
                      <div key={s._id} style={{ padding: '7px 8px', borderRadius: '8px', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem' }}
                        onMouseDown={() => { navigate(`/stock/${s._id}`); closeSearch(); }}>
                        <span><strong>{s.symbol}</strong> <span className="text-gw-muted">{s.companyName.slice(0, 18)}</span></span>
                        <span style={{ color: '#00d09c' }}>{s.currency === 'INR' ? '₹' : '$'}{s.currentPrice}</span>
                      </div>
                    ))}
                  </>
                )}
                {searchRes.mutualFunds?.length > 0 && (
                  <>
                    <div className="text-gw-muted" style={{ fontSize: '0.68rem', fontWeight: 700, padding: '6px 6px 4px' }}>MUTUAL FUNDS</div>
                    {searchRes.mutualFunds.map(f => (
                      <div key={f.code} style={{ padding: '7px 8px', borderRadius: '8px', cursor: 'pointer', fontSize: '0.8rem' }}
                        onMouseDown={() => { navigate('/mutual-funds'); closeSearch(); }}>
                        <strong>{f.shortName}</strong> <span className="text-gw-muted">· {f.category}</span>
                      </div>
                    ))}
                  </>
                )}
                {searchRes.indices?.length > 0 && (
                  <>
                    <div className="text-gw-muted" style={{ fontSize: '0.68rem', fontWeight: 700, padding: '6px 6px 4px' }}>F&amp;O INDICES</div>
                    {searchRes.indices.map(i => (
                      <div key={i.symbol} style={{ padding: '7px 8px', borderRadius: '8px', cursor: 'pointer', fontSize: '0.8rem' }}
                        onMouseDown={() => { navigate(`/fno?symbol=${i.symbol}`); closeSearch(); }}>
                        <strong>{i.name}</strong> <span className="text-gw-muted">Option Chain</span>
                      </div>
                    ))}
                  </>
                )}
                {(searchRes.bonds?.length > 0 || searchRes.ipos?.length > 0) && (
                  <>
                    <div className="text-gw-muted" style={{ fontSize: '0.68rem', fontWeight: 700, padding: '6px 6px 4px' }}>BONDS &amp; IPOs</div>
                    {searchRes.bonds?.map(b => (
                      <div key={b.code} style={{ padding: '6px 8px', cursor: 'pointer', fontSize: '0.8rem' }} onMouseDown={() => { navigate('/bonds'); closeSearch(); }}>
                        📜 {b.name} ({b.yieldPct}%)
                      </div>
                    ))}
                    {searchRes.ipos?.map(ip => (
                      <div key={ip.code} style={{ padding: '6px 8px', cursor: 'pointer', fontSize: '0.8rem' }} onMouseDown={() => { navigate('/ipos'); closeSearch(); }}>
                        📢 {ip.name} ({ip.status})
                      </div>
                    ))}
                  </>
                )}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
            <button className="notif-btn" onClick={toggleCurrency} title="Switch display currency (₹ INR / $ USD)">
              {displayCurrency === 'INR' ? '₹' : '$'}
            </button>
            <button className="notif-btn" onClick={toggleHideBalances} title={hideBalances ? 'Show balances' : 'Hide balances'}>
              {hideBalances ? '🙈' : '👁'}
            </button>

            {user ? (
              <>
                <div className="notif-wrapper">
                  <button className="notif-btn" onClick={() => { setNotifOpen(o => !o); if (!notifOpen) loadNotifications(); }} title="Notifications">
                    🔔{unread > 0 && <span className="notif-dot">{unread}</span>}
                  </button>
                  {notifOpen && (
                    <div className="notif-dropdown">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                        <strong style={{ fontSize: '0.88rem' }}>Notifications</strong>
                        {unread > 0 && <button className="gw-link-btn" onClick={handleMarkAllRead}>Mark read</button>}
                      </div>
                      {notifs.length === 0 ? (
                        <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', padding: '16px 0', textAlign: 'center' }}>No notifications yet</div>
                      ) : notifs.slice(0, 12).map(n => (
                        <div key={n._id} style={{ padding: '8px', borderRadius: '8px', marginBottom: '6px', background: n.read ? 'transparent' : 'rgba(0,208,156,0.08)', borderBottom: '1px solid var(--gw-border)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', fontWeight: 700, color: '#fff' }}>
                            <span>{n.title}</span><span style={{ color: 'var(--gw-green)', fontSize: '0.68rem' }}>{n.category}</span>
                          </div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginTop: '2px' }}>{n.message}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <Link to="/portfolio" className="nav-balance" style={{ textDecoration: 'none', color: '#00d09c', borderColor: 'rgba(0,208,156,0.3)', background: 'rgba(0,208,156,0.08)', fontSize: '0.82rem', padding: '5px 11px' }}>
                  {formatMoney(user.virtualBalance, 'USD', { mask: true })}
                </Link>
                <button className="btn btn-ghost btn-sm" onClick={handleLogout}>Logout</button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn btn-outline btn-sm">Login</Link>
                <Link to="/register" className="btn btn-primary btn-sm">Sign Up</Link>
              </>
            )}
          </div>
        </div>
      </nav>

      <div className="bottom-hub-nav">
        <NavLink to="/market" className={({ isActive }) => `bottom-hub-item${isActive ? ' active' : ''}`}><span style={{ fontSize: '1.15rem' }}>📈</span><span>Stocks</span></NavLink>
        <NavLink to="/fno" className={({ isActive }) => `bottom-hub-item${isActive ? ' active' : ''}`}><span style={{ fontSize: '1.15rem' }}>⚡</span><span>F&amp;O</span></NavLink>
        <NavLink to="/mutual-funds" className={({ isActive }) => `bottom-hub-item${isActive ? ' active' : ''}`}><span style={{ fontSize: '1.15rem' }}>◔</span><span>Mutual Funds</span></NavLink>
        <NavLink to="/loans" className={({ isActive }) => `bottom-hub-item${isActive ? ' active' : ''}`}><span style={{ fontSize: '1.15rem' }}>💳</span><span>Loans</span></NavLink>
      </div>
    </>
  );
};

export default Navbar;
