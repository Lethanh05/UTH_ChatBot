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

export default function ScheduleView({ request, verified, verifying, maintenance, fallback, onVerify, onSessionError }) {
  const { locale, t } = useLocale();
  const [date, setDate] = useState(() => vietnamDate.format(new Date()));
  const [scope, setScope] = useState('day');
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState(null);
  const current = result?.date === date && result.scope === scope && result.revision === revision
    && result.maintenance === maintenance ? result : null;
  const canRead = verified || (maintenance && fallback);
  const isWeek = scope === 'week';
  const step = isWeek ? 7 : 1;
  const previous = addDays(date, -step);
  const next = addDays(date, step);

  useEffect(() => {
    if (!canRead) return;
    const controller = new AbortController();
    const load = async () => {
      try {
        const data = await request('/portal/schedule', {
          method: 'POST', body: JSON.stringify({ date, scope }), signal: controller.signal,
        });
        if (!Array.isArray(data.schedule)) throw new Error('Missing schedule');
        if (!controller.signal.aborted) {
          setResult({ date, scope, revision, maintenance, rows: data.schedule, fetched: data.fetchedAt,
            startDate: data.startDate, endDate: data.endDate });
        }
      } catch (error) {
        if (!controller.signal.aborted && !onSessionError(error, true)) {
          const errorKey = error.payload?.code === 'portal_maintenance' ? 'maintenanceSchedule'
            : error.status === 502 ? 'scheduleIncomplete'
            : error.payload?.code === 'invalid_schedule_date' ? 'scheduleInvalidDate' : 'scheduleFailed';
          setResult({ date, scope, revision, maintenance, errorKey });
        }
      }
    };
    load();
    return () => controller.abort();
  }, [canRead, date, maintenance, onSessionError, request, revision, scope]);

  const dateFormat = new Intl.DateTimeFormat(locale, { dateStyle: isWeek ? 'medium' : 'full', timeZone: 'UTC' });
  const dateLabel = isWeek && current?.startDate && current.endDate
    ? dateFormat.formatRange(new Date(current.startDate + 'T12:00:00Z'), new Date(current.endDate + 'T12:00:00Z'))
    : dateFormat.format(new Date(date + 'T12:00:00Z'));
  const portalLink = <a className="button-secondary" href="https://portal.ut.edu.vn/" target="_blank" rel="noreferrer noopener">{t('openPortal')}</a>;

  return (
    <div className="schedule-view">
      <p className="schedule-intro">{t('scheduleIntro')}</p>
      {!canRead ? (
        <div className="data-state">
          <ShieldCheck size={24} aria-hidden="true" />
          <h2>{t('portalNotVerified')}</h2>
          <p>{t('portalActionHint')}</p>
          <button className="button-primary" onClick={onVerify} disabled={verifying || maintenance}>{t(verifying ? 'verifyingPortal' : 'verifyPortal')}</button>
        </div>
      ) : (
        <>
          <div className="schedule-toolbar">
            <select value={scope} className="schedule-scope-select" aria-label={t('scheduleScope')}
              onChange={(event) => setScope(event.target.value)}>
              <option value="day">{t('scheduleByDay')}</option>
              <option value="week">{t('scheduleByWeek')}</option>
            </select>
            <div className="schedule-date-controls">
              <button className="icon-button" disabled={date <= firstDate} onClick={() => setDate(previous < firstDate ? firstDate : previous)} aria-label={t(isWeek ? 'previousWeek' : 'previousDay')} title={t(isWeek ? 'previousWeek' : 'previousDay')}><ChevronLeft size={20} /></button>
              <input type="date" required min={firstDate} max={lastDate} value={date} aria-label={t(isWeek ? 'scheduleWeekDate' : 'scheduleDate')} onChange={(event) => {
                if (event.target.value && event.target.validity.valid) setDate(event.target.value);
              }} />
              <button className="icon-button" disabled={date >= lastDate} onClick={() => setDate(next > lastDate ? lastDate : next)} aria-label={t(isWeek ? 'nextWeek' : 'nextDay')} title={t(isWeek ? 'nextWeek' : 'nextDay')}><ChevronRight size={20} /></button>
            </div>
            <button className="button-secondary" onClick={() => setDate(vietnamDate.format(new Date()))}>{t(isWeek ? 'currentWeek' : 'today')}</button>
            <button className="icon-button" onClick={() => setRevision((value) => value + 1)} aria-label={t('refreshSchedule')} title={t('refreshSchedule')} disabled={!current}><RefreshCw size={18} /></button>
          </div>
          {!current?.rows?.length && <h2 className="schedule-current-date">{dateLabel}</h2>}
          {!current && <div className="data-state" role="status"><span className="button-spinner" aria-hidden="true" />{t('loadingSchedule')}</div>}
          {current?.errorKey && (
            <div className="data-state">
              <p role="alert">{t(current.errorKey)}</p>
              {!maintenance && <div className="data-state-actions">
                <button className="button-primary" onClick={() => setRevision((value) => value + 1)}>{t('retry')}</button>
                {portalLink}
              </div>}
            </div>
          )}
          {current?.rows && (
            <>
              <ScheduleTable data={current.rows} selectedDateLabel={dateLabel} showDayHeadings={isWeek} />
              <div className="schedule-view-source">
                <span><CalendarDays size={16} aria-hidden="true" />{t('sourcePortal')}</span>
                {current.fetched && <span>{t('scheduleFetched', new Intl.DateTimeFormat(locale, {
                  dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh',
                }).format(new Date(current.fetched)))}</span>}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
