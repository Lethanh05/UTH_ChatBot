import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import { LocaleProvider } from './lib/locale';
import { useLocale } from './lib/useLocale';

const Chat = lazy(() => import('./pages/Chat'));

function ChatLoading() {
  const { t } = useLocale();
  return <main className="loading-state" role="status"><span className="button-spinner" aria-hidden="true" />{t('loadingHistory')}</main>;
}

// COMPONENT AUTH GUARD (Người gác cổng)
// Nhiệm vụ: Kiểm tra xem user có token chưa. Chưa có thì đuổi về trang Login.
const ProtectedRoute = ({ children }) => {
  // Lấy token từ trình duyệt
  const token = localStorage.getItem('token');
  
  if (!token) {
    // Nếu không có token -> Chuyển hướng (Navigate) về trang chủ "/"
    // Thuộc tính replace giúp xóa lịch sử trang hiện tại, user bấm Back sẽ không quay lại trang chat được
    return <Navigate to="/" replace />;
  }
  
  // Nếu có token -> Cho phép render Component con (trang Chat)
  return children;
};

// COMPONENT CHÍNH
// Nhiệm vụ: Khai báo các đường dẫn (Router) của ứng dụng
export default function App() {
  return (
    <LocaleProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Login />} />
          <Route path="/chat/*" element={
            <ProtectedRoute>
              <Suspense fallback={<ChatLoading />}><Chat /></Suspense>
            </ProtectedRoute>
          } />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </LocaleProvider>
  );
}
