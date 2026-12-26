import React, { createContext, useState, useEffect, useCallback } from 'react';

export const CurrencyContext = createContext();

export const USD_INR = 84.0;

export const CurrencyProvider = ({ children }) => {
  const [displayCurrency, setDisplayCurrency] = useState(() => localStorage.getItem('displayCurrency') || 'INR');
  const [hideBalances, setHideBalances] = useState(() => localStorage.getItem('hideBalances') === 'true');
  const [recentStocks, setRecentStocks] = useState(() => {
    try { return JSON.parse(localStorage.getItem('recentStocks') || '[]'); } catch { return []; }
  });
  const [recentFunds, setRecentFunds] = useState(() => {
    try { return JSON.parse(localStorage.getItem('recentFunds') || '[]'); } catch { return []; }
  });

  useEffect(() => {
    localStorage.setItem('displayCurrency', displayCurrency);
  }, [displayCurrency]);

  useEffect(() => {
    localStorage.setItem('hideBalances', String(hideBalances));
  }, [hideBalances]);

  const toggleCurrency = useCallback(() => {
    setDisplayCurrency(prev => (prev === 'INR' ? 'USD' : 'INR'));
  }, []);

  const toggleHideBalances = useCallback(() => {
    setHideBalances(prev => !prev);
  }, []);

  const trackStockView = useCallback((stock) => {
    if (!stock?._id) return;
    setRecentStocks(prev => {
      const filtered = prev.filter(s => s._id !== stock._id);
      const next = [{
        _id: stock._id,
        symbol: stock.symbol,
        companyName: stock.companyName,
        currentPrice: stock.currentPrice,
        percentageChange: stock.percentageChange,
        currency: stock.currency || 'USD',
      }, ...filtered].slice(0, 8);
      localStorage.setItem('recentStocks', JSON.stringify(next));
      return next;
    });
  }, []);

  const trackFundView = useCallback((fund) => {
    if (!fund?.code) return;
    setRecentFunds(prev => {
      const filtered = prev.filter(f => f.code !== fund.code);
      const next = [{
        code: fund.code,
        shortName: fund.shortName || fund.name,
        logoText: fund.logoText,
        logoColor: fund.logoColor,
        y3: fund.returns?.y3,
      }, ...filtered].slice(0, 6);
      localStorage.setItem('recentFunds', JSON.stringify(next));
      return next;
    });
  }, []);

  const toDisplayAmount = useCallback((amount, sourceCurrency = 'USD') => {
    const val = Number(amount) || 0;
    if (sourceCurrency === displayCurrency) return val;
    if (sourceCurrency === 'USD' && displayCurrency === 'INR') return val * USD_INR;
    if (sourceCurrency === 'INR' && displayCurrency === 'USD') return val / USD_INR;
    return val;
  }, [displayCurrency]);

  const formatMoney = useCallback((amount, sourceCurrency = 'USD', opts = {}) => {
    const { mask = false, decimals = 2, signed = false } = opts;
    if (mask && hideBalances) return displayCurrency === 'INR' ? '₹••••••' : '$••••••';
    const converted = toDisplayAmount(amount, sourceCurrency);
    const absVal = Math.abs(converted);
    const sign = converted < 0 ? '-' : (signed && converted > 0 ? '+' : '');
    const sym = displayCurrency === 'INR' ? '₹' : '$';
    const locale = displayCurrency === 'INR' ? 'en-IN' : 'en-US';
    return `${sign}${sym}${absVal.toLocaleString(locale, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`;
  }, [displayCurrency, hideBalances, toDisplayAmount]);

  const formatInr = useCallback((amount, opts = {}) => {
    const { mask = false, decimals = 0, signed = false } = opts;
    if (mask && hideBalances) return '₹••••••';
    const val = Number(amount) || 0;
    const sign = val < 0 ? '-' : (signed && val > 0 ? '+' : '');
    return `${sign}₹${Math.abs(val).toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`;
  }, [hideBalances]);

  const formatNative = useCallback((amount, currency = 'USD', decimals = 2) => {
    const val = Number(amount) || 0;
    const sym = currency === 'INR' ? '₹' : '$';
    const locale = currency === 'INR' ? 'en-IN' : 'en-US';
    return `${sym}${val.toLocaleString(locale, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}`;
  }, []);

  return (
    <CurrencyContext.Provider value={{
      displayCurrency,
      setDisplayCurrency,
      toggleCurrency,
      hideBalances,
      toggleHideBalances,
      formatMoney,
      formatInr,
      formatNative,
      toDisplayAmount,
      recentStocks,
      trackStockView,
      recentFunds,
      trackFundView,
      USD_INR,
    }}>
      {children}
    </CurrencyContext.Provider>
  );
};
