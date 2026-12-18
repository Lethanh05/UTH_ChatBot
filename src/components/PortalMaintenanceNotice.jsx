import { useEffect, useState } from 'react';
import { Clock3 } from 'lucide-react';
import { useLocale } from '../lib/useLocale';
import { maintenanceSeconds } from '../lib/usePortalMaintenance';

export default function PortalMaintenanceNotice({ hint }) {
  const { t } = useLocale();
  const [seconds, setSeconds] = useState(() => maintenanceSeconds());
  useEffect(() => {
    const timer = window.setInterval(() => setSeconds(maintenanceSeconds()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const remaining = new Date(seconds * 1000).toISOString().slice(11, 19);
  return (
    <div className="auth-notice portal-maintenance">
      <Clock3 size={17} aria-hidden="true" />
      <div role="status">
        <strong>{t('maintenanceTitle')}</strong>
        <div>{t(hint)}</div>
      </div>
      <span role="timer" aria-label={t('maintenanceRemaining')}>{remaining}</span>
    </div>
  );
}
