import { lazy, Suspense, useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import { LocaleProvider } from './lib/locale';
import { useLocale } from './lib/useLocale';
import { apiRequest, sessionHasExpired } from './lib/api';

const Chat = lazy(() => import('./pages/Chat'));
const Guest = lazy(() => import('./pages/Guest'));

function ChatLoading() {
  const { t } = useLocale();
  return <main className="loading-state" role="status"><span className="button-spinner" aria-hidden="true" />{t('loadingHistory')}</main>;
}

function SessionRoute({ guest = false }) {
  const [result, setResult] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest('/auth/session', { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setResult({ data }); })
      .catch((error) => { if (!controller.signal.aborted) setResult({ error }); });
    return () => controller.abort();
  }, []);

  if (!result) return <ChatLoading />;
  if (result.error) {
    return <Navigate to="/" replace state={{ sessionExpired: sessionHasExpired(result.error) }} />;
  }
  if (guest !== (result.data.loginMethod === 'guest')) {
    return <Navigate to={guest ? '/chat' : '/guest'} replace />;
  }
  return <Suspense fallback={<ChatLoading />}>
    {guest ? <Guest guestContext={result.data.guestContext} /> : <Chat session={result.data} />}
  </Suspense>;
}

// COMPONENT CHÍNH
// Nhiệm vụ: Khai báo các đường dẫn (Router) của ứng dụng
export default function App() {
  useEffect(() => {
    localStorage.removeItem('token');
    localStorage.removeItem('student');
  }, []);
  return (
    <LocaleProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Login />} />
          <Route path="/chat/*" element={<SessionRoute key="student" />} />
          <Route path="/guest" element={<SessionRoute key="guest" guest />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </LocaleProvider>
  );
}
