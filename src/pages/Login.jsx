import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, BookOpen, CalendarDays, CircleHelp, Eye, EyeOff, Languages, MessageCircle } from 'lucide-react';
import Dialog from '../components/Dialog';
import { apiRequest, sessionHasExpired } from '../lib/api';
import { useLocale } from '../lib/useLocale';
import { usePortalMaintenance } from '../lib/usePortalMaintenance';
import PortalMaintenanceNotice from '../components/PortalMaintenanceNotice';
import uthLogo from '../assets/logo/uth-login-mark.png';

export default function Login() {
  const [mssv, setMssv] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [legacyLink, setLegacyLink] = useState(false);
  const [legacyError, setLegacyError] = useState('');
  const navigate = useNavigate();
  const location = useLocation();
  const [guestContext, setGuestContext] = useState(location.state?.guestContext || '');
  const { locale, setLocale, t } = useLocale();
  const maintenance = usePortalMaintenance();
  useEffect(() => {
    if (maintenance) return;
    setError((current) => current === 'maintenanceFirst' ? '' : current);
    setLegacyError((current) => current === 'maintenanceFirst' ? '' : current);
  }, [maintenance]);
  const invalidCredentials = error === 'invalidCredentials';

  useEffect(() => {
    const controller = new AbortController();
    apiRequest('/auth/session', { signal: controller.signal })
      .then((session) => {
        if (controller.signal.aborted) return;
        if (session.student) navigate('/chat', { replace: true });
        else if (!location.state?.guestContext) setGuestContext(session.guestContext || '');
      })
      .catch(() => {});
    return () => controller.abort();
  }, [location.state?.guestContext, navigate]);

  const submitLogin = async (legacyPassword) => {
    if (isLoading) return;
    setError('');
    setLegacyError('');
    if (!mssv.trim() || !password) {
      setError('requiredFields');
      return;
    }

    setIsLoading(true);
    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        headers: guestContext ? { 'X-UTH-Student': `guest:${guestContext}` } : undefined,
        body: JSON.stringify({ mssv: mssv.trim(), password, remember, legacyPassword }),
      });
      if (!data.student) throw new Error();
      navigate('/chat', { replace: true });
    } catch (requestError) {
      if (requestError.payload?.code === 'legacy_link_required') {
        setLegacyLink(true);
        return;
      }
      if (sessionHasExpired(requestError)) {
        setGuestContext('');
        setLegacyLink(false);
        setError('guestSessionChanged');
        navigate('/', { replace: true, state: null });
        return;
      }
      const message = {
        invalid_credentials: 'invalidCredentials',
        fallback_invalid_credentials: 'fallbackInvalidCredentials',
        portal_unavailable: 'loginPortalUnavailable',
        portal_maintenance: 'maintenanceFirst',
        portal_identity_mismatch: 'portalIdentityMismatch',
        legacy_invalid_credentials: 'legacyInvalidCredentials',
        invalid_login_input: 'requiredFields',
      }[requestError.payload?.code];
      if (legacyPassword !== undefined) setLegacyError(message || 'serverUnavailable');
      else setError(message || 'serverUnavailable');
    } finally {
      setIsLoading(false);
    }
  };

  const cancelLegacyLink = () => {
    if (isLoading) return;
    setLegacyLink(false);
    setLegacyError('');
    setPassword('');
  };

  const startGuest = async () => {
    if (isLoading) return;
    if (guestContext) {
      navigate('/guest', { replace: true });
      return;
    }
    setIsLoading(true);
    setError('');
    try {
      await apiRequest('/auth/guest', { method: 'POST' });
      navigate('/guest', { replace: true });
    } catch {
      setError('serverUnavailable');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="student-login">
      <div className="student-login-content">
        <div className="student-login-shell">
          <aside className="student-campus" aria-labelledby="student-campus-name">
            <div className="student-campus-brand">
              <img className="student-campus-logo" src={uthLogo} width={440} height={180} alt="UTH" />
              <p id="student-campus-name" className="student-campus-name">{t('studentUniversity')}</p>
            </div>
            <div className="student-campus-card">
              <h2>{t('loginTitle')}</h2>
              <p className="student-campus-description">{t('loginIntro')}</p>
              <ul className="student-campus-features">
                <li><span><CalendarDays size={18} aria-hidden="true" /></span>{t('studentLoginSchedule')}</li>
                <li><span><BookOpen size={18} aria-hidden="true" /></span>{t('studySupport')}</li>
                <li><span><MessageCircle size={18} aria-hidden="true" /></span>{t('history')}</li>
              </ul>
            </div>
          </aside>

          <section className="student-signin" aria-labelledby="login-heading">
            <div className="student-login-tools">
              <button
                type="button"
                className="language-switch"
                aria-label={t('switchLanguage')}
                title={t('language')}
                onClick={() => setLocale(locale === 'vi' ? 'en' : 'vi')}
              >
                <Languages size={17} aria-hidden="true" />{locale === 'vi' ? 'EN' : 'VI'}
              </button>
            </div>
            <div className="student-signin-form">
              <h1 id="login-heading">{t('loginHeading')}</h1>
              <p className="auth-card-description">{t('loginDescription')}</p>
              {maintenance && <PortalMaintenanceNotice hint="maintenanceLogin" />}

              <form onSubmit={(event) => { event.preventDefault(); void submitLogin(); }} className="auth-form" aria-busy={isLoading}>
                <div className="form-field">
                  <label htmlFor="student-id">{t('studentId')}</label>
                  <input
                    id="student-id"
                    name="mssv"
                    inputMode="numeric"
                    autoComplete="username"
                    value={mssv}
                    onChange={(event) => { setMssv(event.target.value); setError(''); }}
                    placeholder={t('studentIdPlaceholder')}
                    maxLength={20}
                    disabled={isLoading}
                    required
                    aria-invalid={invalidCredentials || undefined}
                    aria-describedby={invalidCredentials ? 'login-error' : undefined}
                  />
                </div>

                <div className="form-field">
                  <label htmlFor="chatbot-password">{t('password')}</label>
                  <div className="password-input-wrap">
                    <input
                      id="chatbot-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      value={password}
                      onChange={(event) => { setPassword(event.target.value); setError(''); }}
                      placeholder={t('passwordPlaceholder')}
                      maxLength={1024}
                      disabled={isLoading}
                      required
                      aria-invalid={invalidCredentials || undefined}
                      aria-describedby={invalidCredentials ? 'login-error' : undefined}
                    />
                    <button
                      className="password-visibility"
                      type="button"
                      onClick={() => setShowPassword((value) => !value)}
                      aria-label={showPassword ? t('hidePassword') : t('showPassword')}
                      disabled={isLoading}
                    >
                      {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                    </button>
                  </div>
                </div>

                <label className="remember-login">
                  <input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} disabled={isLoading} />
                  {t('rememberLogin')}
                </label>

                {(error || location.state?.sessionExpired) && (
                  <p id="login-error" className={error ? 'form-error' : 'auth-notice'} role={error ? 'alert' : 'status'}>
                    {t(error || 'sessionExpired')}
                  </p>
                )}
                <button className="auth-submit" type="submit" disabled={isLoading}>
                  {t(isLoading ? 'signingIn' : 'signIn')}
                  {isLoading ? <span className="button-spinner" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}
                </button>
              </form>
              <button type="button" className="button-secondary guest-login" onClick={startGuest} disabled={isLoading}>
                {t('continueAsGuest')}
              </button>
              <button type="button" className="auth-help student-login-help" onClick={() => setShowHelp(true)}>
                <span className="student-login-help-icon"><CircleHelp size={18} aria-hidden="true" /></span>
                <span><strong>{t('loginHelp')}</strong><span>{t('studentLoginHelpShort')}</span></span>
              </button>
            </div>
          </section>
        </div>
      </div>

      <footer className="student-login-footer">
        <p>{t('studentProject')}</p>
        <p className="student-login-footer-team">{t('studentProjectTeam')}</p>
      </footer>

      {showHelp && (
        <Dialog onClose={() => setShowHelp(false)} labelledBy="login-help-heading">
          <h2 id="login-help-heading">{t('loginHelp')}</h2>
          <ul className="login-help-cases dialog-description">
            <li>{t('loginHelpAppPassword')}</li>
            <li>{t('loginHelpPortalPassword')}</li>
            <li>{t('loginHelpOutage')}</li>
          </ul>
          <div className="dialog-actions">
            <button type="button" className="button-secondary" onClick={() => setShowHelp(false)}>{t('close')}</button>
            <a className="button-primary" href="https://portal.ut.edu.vn/" target="_blank" rel="noopener noreferrer">{t('openPortal')}</a>
          </div>
        </Dialog>
      )}
      {legacyLink && (
        <Dialog onClose={cancelLegacyLink} labelledBy="legacy-link-heading">
          <h2 id="legacy-link-heading">{t('linkLegacyAccount')}</h2>
          <p className="dialog-description">{t('legacyLinkRequired')}</p>
          <form onSubmit={(event) => {
            event.preventDefault();
            const form = event.currentTarget;
            const oldPassword = new FormData(form).get('legacyPassword');
            form.reset();
            void submitLogin(oldPassword);
          }}>
            <label className="dialog-label" htmlFor="legacy-password">{t('legacyPassword')}</label>
            <input id="legacy-password" name="legacyPassword" type="password" className="dialog-input" data-dialog-focus
              autoComplete="off" required maxLength={1024} disabled={isLoading} />
            {legacyError && <p className="form-error" role="alert">{t(legacyError)}</p>}
            <div className="dialog-actions">
              <button type="button" className="button-secondary" onClick={cancelLegacyLink} disabled={isLoading}>{t('cancel')}</button>
              <button type="submit" className="button-primary" disabled={isLoading}>{t(isLoading ? 'signingIn' : 'linkLegacyAccount')}</button>
            </div>
          </form>
        </Dialog>
      )}
    </main>
  );
}
