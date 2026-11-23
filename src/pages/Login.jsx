import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, BookOpen, CalendarDays, CircleHelp, Eye, EyeOff, Languages, MessageCircle } from 'lucide-react';
import Dialog from '../components/Dialog';
import { apiRequest } from '../lib/api';
import { useLocale } from '../lib/useLocale';
import uthLogo from '../assets/logo/uth-login-mark.png';

export default function Login() {
  const [mssv, setMssv] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { locale, setLocale, t } = useLocale();
  const invalidCredentials = error === 'invalidCredentials';

  useEffect(() => {
    if (localStorage.getItem('token')) navigate('/chat', { replace: true });
  }, [navigate]);

  const handleLogin = async (event) => {
    event.preventDefault();
    if (isLoading) return;
    setError('');
    if (!mssv.trim() || !password) {
      setError('requiredFields');
      return;
    }

    setIsLoading(true);
    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ mssv: mssv.trim(), password }),
      });
      if (!data.token) throw new Error();
      localStorage.setItem('token', data.token);
      localStorage.setItem('student', JSON.stringify(data.student ?? null));
      navigate('/chat', { replace: true });
    } catch (requestError) {
      if (requestError.status === 401) setError('invalidCredentials');
      else if (requestError.status === 400) setError('requiredFields');
      else setError('serverUnavailable');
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

              <form onSubmit={handleLogin} className="auth-form" aria-busy={isLoading}>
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
                    disabled={isLoading}
                    required
                    aria-invalid={invalidCredentials || undefined}
                    aria-describedby={invalidCredentials ? 'login-error' : undefined}
                  />
                </div>

                <div className="form-field">
                  <label htmlFor="portal-password">{t('password')}</label>
                  <div className="password-input-wrap">
                    <input
                      id="portal-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      value={password}
                      onChange={(event) => { setPassword(event.target.value); setError(''); }}
                      placeholder={t('passwordPlaceholder')}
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
          <p className="dialog-description">{t('loginHelpHint')}</p>
          <div className="dialog-actions">
            <button type="button" className="button-secondary" onClick={() => setShowHelp(false)}>{t('close')}</button>
            <a className="button-primary" href="https://portal.ut.edu.vn/" target="_blank" rel="noopener noreferrer">{t('openPortal')}</a>
          </div>
        </Dialog>
      )}
    </main>
  );
}
