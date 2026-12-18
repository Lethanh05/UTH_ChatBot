import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Languages, Send, Trash2 } from 'lucide-react';
import Brand from '../components/Brand';
import Dialog from '../components/Dialog';
import MessageContent from '../components/MessageContent';
import StudyModeSelect from '../components/StudyModeSelect';
import { apiRequest, chatInputErrorKey, sessionHasExpired } from '../lib/api';
import { useSessionActivity } from '../lib/useSessionActivity';
import { useLocale } from '../lib/useLocale';
import { usePortalMaintenance } from '../lib/usePortalMaintenance';
import PortalMaintenanceNotice from '../components/PortalMaintenanceNotice';
import '../chat-theme.css';

export default function Guest({ guestContext }) {
  const navigate = useNavigate();
  const { locale, setLocale, t } = useLocale();
  const maintenance = usePortalMaintenance();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [studyMode, setStudyMode] = useState('auto');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [showClear, setShowClear] = useState(false);
  const scroll = useRef(null);
  const guestRequest = useCallback((path, options = {}) => apiRequest(path, {
    ...options, headers: { 'X-UTH-Student': `guest:${guestContext}` },
  }), [guestContext]);
  const endExpiredSession = useCallback(() => navigate('/', { replace: true, state: { sessionExpired: true } }), [navigate]);
  useSessionActivity(guestRequest, endExpiredSession);
  useEffect(() => {
    const controller = new AbortController();
    guestRequest('/auth/guest/messages', { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setMessages(data.messages); })
      .catch((requestError) => {
        if (controller.signal.aborted) return;
        if (sessionHasExpired(requestError)) endExpiredSession();
        else setError('loadFailed');
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [guestRequest, endExpiredSession]);

  useLayoutEffect(() => {
    if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [messages]);

  const send = async (event) => {
    event.preventDefault();
    const text = input.trim();
    if (!text || pending || loading) return;
    setPending(true);
    setError('');
    try {
      const answer = await guestRequest('/auth/guest/messages', {
        method: 'POST', body: JSON.stringify({ text, language: locale, study_mode: studyMode }),
      });
      setMessages((previous) => [...previous, { id: answer.id, text, answer: answer.text }]);
      setInput('');
    } catch (requestError) {
      if (sessionHasExpired(requestError)) endExpiredSession();
      else setError(chatInputErrorKey(requestError) || (requestError.payload?.code === 'guest_chat_full' ? 'guestChatFull' : 'serverUnavailable'));
    } finally {
      setPending(false);
    }
  };

  const clearMessages = async () => {
    if (pending) return;
    setPending(true);
    setError('');
    try {
      await guestRequest('/auth/guest/messages', { method: 'DELETE' });
      setMessages([]);
      setShowClear(false);
    } catch (requestError) {
      if (sessionHasExpired(requestError)) endExpiredSession();
      else {
        setShowClear(false);
        setError('actionFailed');
      }
    } finally {
      setPending(false);
    }
  };

  const leave = async () => {
    setPending(true);
    try {
      await guestRequest('/auth/logout', { method: 'POST' });
      navigate('/', { replace: true });
    } catch (requestError) {
      if (sessionHasExpired(requestError)) endExpiredSession();
      else setError('logoutFailed');
      setPending(false);
    }
  };

  return (
    <main className="chat-app-shell" data-theme="light">
      <section className="chat-main">
        <header className="chat-header guest-header">
          <div className="chat-header-left">
            <Brand />
            <div className="chat-title-wrap"><h1>{t('guestMode')}</h1></div>
          </div>
          <div className="chat-header-actions">
            <button type="button" className="language-switch chat-language-switch" onClick={() => setLocale(locale === 'vi' ? 'en' : 'vi')} aria-label={t('switchLanguage')}>
              <Languages size={17} aria-hidden="true" />{locale === 'vi' ? 'EN' : 'VI'}
            </button>
            <button type="button" className="button-secondary" disabled={pending || !messages.length}
              onClick={() => setShowClear(true)} aria-label={t('clearGuestChat')} title={t('clearGuestChat')}>
              <Trash2 size={17} aria-hidden="true" />
            </button>
            <button type="button" className="button-secondary" disabled={pending}
              onClick={() => navigate('/', { state: { guestContext } })}>{t('signIn')}</button>
            <button type="button" className="button-secondary" onClick={leave} disabled={pending}>{t('leaveGuest')}</button>
          </div>
        </header>
        {maintenance && <PortalMaintenanceNotice hint="maintenanceGuest" />}
        <div className="conversation-scroll" ref={scroll}>
          <div className="message-list">
            <p className="auth-notice">{t('guestNotice')}</p>
            {loading && <p role="status">{t('loadingHistory')}</p>}
            {messages.map(({ id, text, answer }) => (
              <div key={id} className="guest-turn">
                <div className="message-bubble message-bubble-user"><MessageContent text={text} plain /></div>
                <div className="message-bubble message-bubble-assistant"><MessageContent text={answer} /></div>
              </div>
            ))}
          </div>
        </div>
        <footer className="composer-area">
          {error && <p className="form-error" role="alert">{t(error)}</p>}
          <StudyModeSelect value={studyMode} onChange={setStudyMode} disabled={pending || loading} />
          <form className="composer-shell" onSubmit={send}>
            <textarea value={input} onChange={(event) => setInput(event.target.value)} rows={1} maxLength={4000}
              placeholder={t('chatPlaceholder')} aria-label={t('chatPlaceholder')} aria-describedby="guest-chat-privacy-hint"
              disabled={pending || loading} />
            <button className="send-button" type="submit" disabled={pending || loading || !input.trim()} aria-label={t('send')}>
              <Send size={18} aria-hidden="true" />
            </button>
          </form>
          <p className="composer-privacy-hint" id="guest-chat-privacy-hint">{t('chatPrivacyHint')}</p>
        </footer>
      </section>
      {showClear && <Dialog onClose={() => !pending && setShowClear(false)} labelledBy="clear-guest-heading">
        <h2 id="clear-guest-heading">{t('clearGuestChat')}</h2>
        <p className="dialog-description">{t('clearGuestChatHint')}</p>
        <div className="dialog-actions">
          <button type="button" className="button-secondary" onClick={() => setShowClear(false)} disabled={pending} data-dialog-focus>{t('cancel')}</button>
          <button type="button" className="button-danger" onClick={clearMessages} disabled={pending}>{t('delete')}</button>
        </div>
      </Dialog>}
    </main>
  );
}
