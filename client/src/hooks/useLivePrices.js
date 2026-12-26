import { useEffect, useState } from 'react';
import { io } from 'socket.io-client';

let socketInstance = null;

const getSocketUrl = () => {
  if (typeof window !== 'undefined' && window.location.hostname && window.location.hostname !== 'localhost') {
    return `${window.location.protocol}//${window.location.hostname}:5000`;
  }
  return 'http://localhost:5000';
};

/**
 * Singleton Socket.io hook — connects to Python FastAPI backend once, shared across the app.
 * Automatically joins logged-in user's private notification room.
 */
const useLivePrices = () => {
  const [prices, setPrices] = useState({});
  const [indices, setIndices] = useState({});
  const [mfNavs, setMfNavs] = useState({});
  const [newsEvents, setNewsEvents] = useState([]);
  const [notification, setNotification] = useState(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!socketInstance) {
      socketInstance = io(getSocketUrl(), {
        transports: ['websocket', 'polling'],
        reconnectionAttempts: 8,
        reconnectionDelay: 1500
      });
    }

    const socket = socketInstance;

    const joinRoom = () => {
      try {
        const saved = localStorage.getItem('userInfo');
        if (saved) {
          const parsed = JSON.parse(saved);
          if (parsed?._id) socket.emit('joinUserRoom', { userId: parsed._id });
        }
      } catch {}
    };

    const onConnect = () => {
      setConnected(true);
      joinRoom();
    };
    const onDisconnect = () => setConnected(false);

    const onPriceUpdate = (data) => {
      setPrices(prev => ({
        ...prev,
        [data._id]: {
          currentPrice: data.currentPrice,
          priceChange: data.priceChange,
          percentageChange: data.percentageChange,
          previousPrice: data.previousPrice,
          symbol: data.symbol,
          currency: data.currency || prev[data._id]?.currency || 'USD',
        }
      }));
    };

    const onNewsEvent = (data) => {
      setNewsEvents(prev => [data, ...prev].slice(0, 10));
    };

    const onOrderFilled = (data) => {
      setNotification({
        type: 'ORDER_FILLED',
        message: data.message,
        data,
        timestamp: Date.now()
      });
    };

    const onPriceAlert = (data) => {
      setNotification({
        type: 'PRICE_ALERT',
        message: data.message,
        data,
        timestamp: Date.now()
      });
    };

    const onIndexUpdate = (data) => {
      setIndices(prev => ({ ...prev, [data.symbol]: data }));
    };

    const onMfNavUpdate = (data) => {
      setMfNavs(prev => ({ ...prev, [data.code]: data }));
    };

    const onUserNotif = (data) => {
      setNotification({
        type: data.type || 'INFO',
        message: data.message,
        data,
        timestamp: Date.now()
      });
    };

    socket.on('connect', onConnect);
    socket.on('disconnect', onDisconnect);
    socket.on('priceUpdate', onPriceUpdate);
    socket.on('newsEvent', onNewsEvent);
    socket.on('orderFilled', onOrderFilled);
    socket.on('orderFilledNotification', onOrderFilled);
    socket.on('priceAlert', onPriceAlert);
    socket.on('priceAlertNotification', onPriceAlert);
    socket.on('indexUpdate', onIndexUpdate);
    socket.on('mfNavUpdate', onMfNavUpdate);
    socket.on('userNotification', onUserNotif);
    socket.on('userNotificationGlobal', onUserNotif);

    if (socket.connected) {
      setConnected(true);
      joinRoom();
    }

    return () => {
      socket.off('connect', onConnect);
      socket.off('disconnect', onDisconnect);
      socket.off('priceUpdate', onPriceUpdate);
      socket.off('newsEvent', onNewsEvent);
      socket.off('orderFilled', onOrderFilled);
      socket.off('orderFilledNotification', onOrderFilled);
      socket.off('priceAlert', onPriceAlert);
      socket.off('priceAlertNotification', onPriceAlert);
      socket.off('indexUpdate', onIndexUpdate);
      socket.off('mfNavUpdate', onMfNavUpdate);
      socket.off('userNotification', onUserNotif);
      socket.off('userNotificationGlobal', onUserNotif);
    };
  }, []);

  return { prices, indices, mfNavs, newsEvents, notification, connected };
};

export default useLivePrices;
