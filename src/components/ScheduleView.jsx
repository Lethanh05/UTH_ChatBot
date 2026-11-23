import { CalendarDays, ChevronLeft, ChevronRight, RefreshCw, ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useLocale } from '../lib/useLocale';
import ScheduleTable from './RichUI';

const vietnamDate = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Ho_Chi_Minh' });
const firstDate = '2000-01-01';
const lastDate = '2099-12-31';

function addDays(date, days) {
  const next = new Date(date + 'T12:00:00Z');
  next.setUTCDate(next.getUTCDate() + days);
  return next.toISOString().slice(0, 10);
}

export default function ScheduleView({ request, verified, verifying, onVerify, onSessionError }) {
  const { locale, t } = useLocale();
  const [date, setDate] = useState(() => vietnamDate.format(new Date()));
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState(null);
  const current = result?.date === date && result.revision === revision ? result : null;

  useEffect(() => {
    if (!verified) return;
    const controller = new AbortController();
    const load = async () => {
      try {
        const data = await request('/portal/schedule', {
          method: 'POST', body: JSON.stringify({ date }), signal: controller.signal,
        });
        if (!Array.isArray(data.schedule)) throw new Error('Missing schedule');
        if (!controller.signal.aborted) {
          setResult({ date, revision, rows: data.schedule, fetched: new Date() });
        }
      } catch (error) {
        if (!controller.signal.aborted && !onSessionError(error, true)) {
          setResult({ date, revision, failed: true });
        }
      }
    };
    load();
    return () => controller.abort();
  }, [date, onSessionError, request, revision, verified]);

  const dateLabel = new Intl.DateTimeFormat(locale, { dateStyle: 'full', timeZone: 'UTC' })
    .format(new Date(date + 'T12:00:00Z'));
  const portalLink = <a className="button-secondary" href="https://portal.ut.edu.vn/" target="_blank" rel="noreferrer noopener">{t('openPortal')}</a>;

  return (
    <div className="schedule-view">
      <p className="schedule-intro">{t('scheduleIntro')}</p>
      {!verified ? (
        <div className="data-state">
          <ShieldCheck size={24} aria-hidden="true" />
          <h2>{t('portalNotVerified')}</h2>
          <p>{t('portalActionHint')}</p>
          <button className="button-primary" onClick={onVerify} disabled={verifying}>{t(verifying ? 'verifyingPortal' : 'verifyPortal')}</button>
        </div>
      ) : (
        <>
          <div className="schedule-toolbar">
            <div className="schedule-date-controls">
              <button className="icon-button" disabled={date <= firstDate} onClick={() => setDate((value) => addDays(value, -1))} aria-label={t('previousDay')} title={t('previousDay')}><ChevronLeft size={20} /></button>
              <input type="date" required min={firstDate} max={lastDate} value={date} aria-label={t('scheduleDate')} onChange={(event) => {
                if (event.target.value && event.target.validity.valid) setDate(event.target.value);
              }} />
              <button className="icon-button" disabled={date >= lastDate} onClick={() => setDate((value) => addDays(value, 1))} aria-label={t('nextDay')} title={t('nextDay')}><ChevronRight size={20} /></button>
            </div>
            <button className="button-secondary" onClick={() => setDate(vietnamDate.format(new Date()))}>{t('today')}</button>
            <button className="icon-button" onClick={() => setRevision((value) => value + 1)} aria-label={t('refreshSchedule')} title={t('refreshSchedule')} disabled={!current}><RefreshCw size={18} /></button>
          </div>
          {!current?.rows?.length && <h2 className="schedule-current-date">{dateLabel}</h2>}
          {!current && <div className="data-state" role="status"><span className="button-spinner" aria-hidden="true" />{t('loadingSchedule')}</div>}
          {current?.failed && (
            <div className="data-state">
              <p role="alert">{t('scheduleFailed')}</p>
              <div className="data-state-actions">
                <button className="button-primary" onClick={() => setRevision((value) => value + 1)}>{t('retry')}</button>
                {portalLink}
              </div>
            </div>
          )}
          {current?.rows && (
            <>
              <ScheduleTable data={current.rows} selectedDateLabel={dateLabel} />
              <div className="schedule-view-source">
                <span><CalendarDays size={16} aria-hidden="true" />{t('sourcePortal')}</span>
                <span>{t('scheduleFetched', new Intl.DateTimeFormat(locale, {
                  dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh',
                }).format(current.fetched))}</span>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
