import { useEffect, useState } from 'react';

// Vietnam uses UTC+7 year-round, regardless of the browser's timezone.
export function maintenanceSeconds(now = Date.now()) {
  const local = (now + 7 * 3600000) % 86400000;
  return local >= 3600000 && local < 4 * 3600000 ? Math.ceil((4 * 3600000 - local) / 1000) : 0;
}

export function usePortalMaintenance() {
  const [active, setActive] = useState(() => maintenanceSeconds() > 0);
  useEffect(() => {
    let timer;
    function check() {
      window.clearTimeout(timer);
      setActive(maintenanceSeconds() > 0);
      timer = window.setTimeout(check, 60000 - Date.now() % 60000);
    }
    check();
    document.addEventListener('visibilitychange', check);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', check);
    };
  }, []);
  return active;
}
