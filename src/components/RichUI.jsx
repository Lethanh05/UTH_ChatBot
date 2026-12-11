import { CalendarDays, CircleAlert, CircleCheck, Clock3, MapPin } from 'lucide-react';
import { useLocale } from '../lib/useLocale';

function dateParts(value) {
  const parts = value.replaceAll('.', '/').replaceAll('-', '/').split('/');
  if (parts.length !== 3 || !parts.every((part) => /^\d+$/.test(part))) return null;
  const [year, month, day] = (parts[0].length === 4 ? parts : [...parts].reverse()).map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return null;
  return date;
}

function displayValue(...values) {
  return values.find((value) => typeof value === 'string' && value.trim() && !/^(?:--:--|none|null)(?:\s*-\s*(?:none|null))?$/i.test(value.trim()));
}

function lessonStatus(value) {
  const label = value?.trim().toLocaleLowerCase('vi');
  if (/^(tạm ngưng|tạm nghỉ|hủy|đã hủy|suspended|cancelled|canceled)$/.test(label)) return 'paused';
  if (/^(bình thường|active|normal|scheduled)$/.test(label)) return 'normal';
  return 'unknown';
}

export default function ScheduleTable({ data, selectedDateLabel, showDayHeadings = !selectedDateLabel }) {
  const { locale, t } = useLocale();
  const rows = Array.isArray(data) ? data.filter((item) => item && typeof item === 'object') : [];
  if (!rows.length) {
    return (
      <div className="schedule-empty">
        <CalendarDays size={21} aria-hidden="true" />
        <span>{t('emptySchedule')}</span>
      </div>
    );
  }

  const days = new Map();
  const counts = { normal: 0, paused: 0, unknown: 0 };
  for (const row of rows) {
    const date = displayValue(row.date, row.ngay_hoc) || '';
    const parsed = dateParts(date);
    const key = parsed?.toISOString() || date;
    const label = parsed
      ? new Intl.DateTimeFormat(locale, { dateStyle: 'full', timeZone: 'UTC' }).format(parsed)
      : date || t('scheduleUnknownDate');
    const status = displayValue(row.status, row.trang_thai);
    const state = lessonStatus(status);
    counts[state] += 1;
    if (!days.has(key)) days.set(key, { label, lessons: [] });
    days.get(key).lessons.push({
      subject: displayValue(row.subject, row.ten_mon),
      room: displayValue(row.room, row.phong_hoc),
      time: displayValue(row.time, row.thoi_gian),
      status: state === 'unknown' ? t('scheduleStatusUnknown') : status,
      state,
    });
  }
  const summary = [t('scheduleClassCount', counts.normal)];
  if (counts.paused) summary.push(t('schedulePaused', counts.paused));
  if (counts.unknown) summary.push(t('scheduleUnknownStatusCount', counts.unknown));

  return (
    <section className="schedule-card" aria-label={selectedDateLabel || t('scheduleTitle')}>
      <div className="schedule-card-heading">
        <span className="schedule-heading-icon"><CalendarDays size={21} aria-hidden="true" /></span>
        <div>
          {selectedDateLabel ? <h2>{selectedDateLabel}</h2> : <h3>{t('scheduleTitle')}</h3>}
          <p>{summary.join(' · ')}</p>
        </div>
      </div>
      <div className="schedule-days">
        {[...days.entries()].map(([date, { label, lessons }]) => (
          <section className="schedule-day" key={date}>
            {showDayHeadings && <h4>{label}</h4>}
            <div className="schedule-day-classes">
              {lessons.map((item, index) => (
                <article className={'schedule-class schedule-class-' + item.state} key={index}>
                  <div className="schedule-class-time">
                    <Clock3 size={16} aria-hidden="true" />
                    <span>{item.time || t('timeUnlisted')}</span>
                  </div>
                  <div className="schedule-class-details">
                    <p className="schedule-class-subject">{item.subject || t('noSubject')}</p>
                    <p className="schedule-class-room"><MapPin size={15} aria-hidden="true" /><span>{item.room || t('noRoom')}</span></p>
                  </div>
                  {item.status && (
                    <span className="schedule-class-status">
                      {item.state === 'normal' && <CircleCheck size={14} aria-hidden="true" />}
                      {item.state === 'paused' && <CircleAlert size={14} aria-hidden="true" />}
                      <span>{item.status}</span>
                    </span>
                  )}
                </article>
              ))}
            </div>
          </section>
        ))}
      </div>
    </section>
  );
}
