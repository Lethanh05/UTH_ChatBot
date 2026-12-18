import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import {
  ArrowDown, ArrowUpRight, BookOpen, CalendarDays, Check, ChevronDown, ClipboardList, Copy, Globe2, LogOut, Menu, MessageCircle,
  Moon, MoreHorizontal, Pencil, Pin, Plus, Search, Send, ShieldCheck, Sparkles, Sun, Trash2, Wifi,
  WifiOff, X,
} from 'lucide-react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import Brand from '../components/Brand';
import Dialog from '../components/Dialog';
import ScheduleTable from '../components/RichUI';
import MessageContent from '../components/MessageContent';
import ScheduleView from '../components/ScheduleView';
import StudyModeSelect from '../components/StudyModeSelect';
import { apiErrorMessage, apiRequest, chatInputErrorKey, sessionHasExpired } from '../lib/api';
import { useSessionActivity } from '../lib/useSessionActivity';
import { useLocale } from '../lib/useLocale';
import { usePortalMaintenance } from '../lib/usePortalMaintenance';
import PortalMaintenanceNotice from '../components/PortalMaintenanceNotice';
import uthLogo from '../assets/logo/uth-mark.png';
import '../chat-theme.css';

const themeStorageKey = 'uth-chat-theme';
const mobileQuery = '(max-width: 760px)';
function subscribeToMobile(callback) {
  const query = window.matchMedia(mobileQuery);
  query.addEventListener('change', callback);
  return () => query.removeEventListener('change', callback);
}
function isMobileLayout() {
  return window.matchMedia(mobileQuery).matches;
}

const suggestedPrompts = [
  ['explainTopic', BookOpen],
  ['practiceTopic', ClipboardList],
  ['studyPlan', Sparkles],
];

function scrollToLatest(list) {
  if (list) list.scrollTop = list.scrollHeight;
}

function savedTheme() {
  try {
    return localStorage.getItem(themeStorageKey) === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

function studentInitial(student) {
  return (student?.display_name || student?.mssv || 'U').trim().slice(0, 1).toLocaleUpperCase();
}

function messageTime(value, locale) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat(locale === 'en' ? 'en-US' : 'vi-VN', {
    hour: '2-digit', minute: '2-digit',
  }).format(date);
}

function conversationGroup(value, locale, t) {
  if (!value) return t('earlier');
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return t('earlier');
  const now = new Date();
  const key = (item) => `${item.getFullYear()}-${item.getMonth()}-${item.getDate()}`;
  if (key(date) === key(now)) return t('today');
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (key(date) === key(yesterday)) return t('yesterday');
  return new Intl.DateTimeFormat(locale === 'en' ? 'en-US' : 'vi-VN', {
    month: 'short', year: 'numeric',
  }).format(date);
}

function isPinned(conversation) {
  return Number(conversation.is_pinned || 0) !== 0;
}

function displayConversationTitle(title, t) {
  return !title || title === 'Đoạn chat mới' || title === 'New conversation'
    ? t('unnamedConversation')
    : title;
}

export default function Chat({ session }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [studyMode, setStudyMode] = useState('auto');
  const [isLoading, setIsLoading] = useState(false);
  const [isCreatingConversation, setIsCreatingConversation] = useState(false);
  const [isMessagesLoading, setIsMessagesLoading] = useState(false);
  const [isBooting, setIsBooting] = useState(true);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [activeConversationMenuId, setActiveConversationMenuId] = useState(null);
  const [student, setStudent] = useState(session.student);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [theme, setTheme] = useState(savedTheme);
  const [serverState, setServerState] = useState('checking');
  const [portalBusy, setPortalBusy] = useState(false);
  const [logoutBusy, setLogoutBusy] = useState(false);
  const [loginMethod, setLoginMethod] = useState(session.loginMethod);
  const [portalDialog, setPortalDialog] = useState(false);
  const [portalError, setPortalError] = useState('');
  const [passwordSyncRequired, setPasswordSyncRequired] = useState(session.passwordSyncRequired);
  const [passwordSyncPending, setPasswordSyncPending] = useState(session.passwordSyncPending);
  const [guestTransferPending, setGuestTransferPending] = useState(session.guestConversationPending);
  const [accessDecisionBusy, setAccessDecisionBusy] = useState(false);
  const [accessDecisionError, setAccessDecisionError] = useState('');
  const [toast, setToast] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [dialogBusy, setDialogBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const [renameValue, setRenameValue] = useState('');
  const [canJump, setCanJump] = useState(false);
  const conversationScrollRef = useRef(null);
  const keepAtEnd = useRef(true);
  const drafts = useRef(new Map());
  const mobileMenuTrigger = useRef(null);
  const conversationTrigger = useRef(null);
  const composerRef = useRef(null);
  const toastTimer = useRef(null);
  const userMenuRef = useRef(null);
  const navigate = useNavigate();
  const navigateRef = useRef(navigate);
  const { pathname } = useLocation();
  const showingSchedule = pathname === '/chat/lich-hoc';
  const isMobile = useSyncExternalStore(subscribeToMobile, isMobileLayout);
  const { locale, setLocale, t } = useLocale();
  const maintenance = usePortalMaintenance();
  const isDarkTheme = theme === 'dark';

  useLayoutEffect(() => {
    navigateRef.current = navigate;
  }, [navigate]);

  const request = useCallback((path, options = {}) => {
    const headers = new Headers(options.headers);
    headers.set('X-UTH-Student', String(session.student.id));
    return apiRequest(path, { ...options, headers });
  }, [session.student.id]);

  const notify = useCallback((text, kind = 'success', localizedKey = false) => {
    setToast({ text, kind, localizedKey });
    window.clearTimeout(toastTimer.current);
    if (kind !== 'error') toastTimer.current = window.setTimeout(() => setToast(null), 3600);
  }, []);

  const handleSessionError = useCallback((error, fromPortal = false) => {
    if (fromPortal && error?.payload?.code === 'portal_session_required') {
      setStudent((current) => ({ ...current, portal_verified: 0 }));
      return true;
    }
    if (!sessionHasExpired(error)) return false;
    navigateRef.current('/', { replace: true, state: { sessionExpired: true } });
    return true;
  }, []);
  const updateAccess = useCallback((data) => {
    setPasswordSyncRequired(data.passwordSyncRequired);
    setPasswordSyncPending(data.passwordSyncPending);
    setGuestTransferPending(data.guestConversationPending);
  }, []);
  const inspectSession = useCallback((data) => {
    setStudent(data.student);
    setLoginMethod(data.loginMethod);
    updateAccess(data);
  }, [updateAccess]);
  useSessionActivity(request, handleSessionError, {
    onSession: inspectSession, paused: portalBusy || accessDecisionBusy || logoutBusy,
  });

  const loadMessages = useCallback(async (conversationId, signal) => {
    setIsMessagesLoading(true);
    try {
      const data = await request(`/conversations/${conversationId}`, { signal });
      if (signal?.aborted) return false;
      keepAtEnd.current = true;
      setActiveConversationId(conversationId);
      setMessages(Array.isArray(data.messages) ? data.messages : []);
      setMobileNavOpen(false);
      return true;
    } catch (error) {
      if (!signal?.aborted && !handleSessionError(error)) notify('loadFailed', 'error', true);
      return false;
    } finally {
      if (!signal?.aborted) setIsMessagesLoading(false);
    }
  }, [handleSessionError, notify, request]);

  const loadConversations = useCallback(async (signal) => {
    try {
      const data = await request('/conversations', { signal });
      if (signal?.aborted) return null;
      const rows = Array.isArray(data.conversations) ? data.conversations : [];
      setConversations(rows);
      return rows;
    } catch (error) {
      if (!signal?.aborted && !handleSessionError(error)) notify('loadFailed', 'error', true);
      return null;
    }
  }, [handleSessionError, notify, request]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const initialize = async () => {
      const rows = await loadConversations(signal);
      if (signal.aborted) return;
      if (rows?.length) await loadMessages(rows[0].id, signal);
      if (!signal.aborted) setIsBooting(false);
    };
    const checkServer = async () => {
      try {
        await apiRequest('/health', { signal });
        if (!signal.aborted) setServerState('online');
      } catch {
        if (!signal.aborted) setServerState('offline');
      }
    };
    initialize();
    checkServer();
    const healthInterval = window.setInterval(checkServer, 30000);
    return () => {
      controller.abort();
      window.clearInterval(healthInterval);
      window.clearTimeout(toastTimer.current);
    };
  }, [loadConversations, loadMessages]);

  useLayoutEffect(() => {
    if (!showingSchedule && keepAtEnd.current) scrollToLatest(conversationScrollRef.current);
  }, [messages, isLoading, showingSchedule, isMessagesLoading, isBooting]);

  useLayoutEffect(() => {
    const composer = composerRef.current;
    if (!composer) return;
    composer.style.height = 'auto';
    composer.style.height = `${composer.scrollHeight}px`;
    if (keepAtEnd.current) scrollToLatest(conversationScrollRef.current);
  }, [input, showingSchedule]);

  useEffect(() => {
    const closeMenus = (event) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target)) setShowUserMenu(false);
      if (!event.target?.closest?.('[data-conversation-menu]') && !event.target?.closest?.('[data-menu-trigger]')) {
        setActiveConversationMenuId(null);
      }
    };
    document.addEventListener('mousedown', closeMenus);
    return () => document.removeEventListener('mousedown', closeMenus);
  }, []);

  const activeConversation = conversations.find((item) => item.id === activeConversationId);
  const title = displayConversationTitle(activeConversation?.title, t);
  const isPortalVerified = Boolean(Number(student?.portal_verified || 0));
  const busy = isLoading || isCreatingConversation || isMessagesLoading || isBooting;
  const accessDecision = portalDialog || isBooting ? null : passwordSyncPending ? 'sync' : guestTransferPending ? 'transfer' : null;

  const filteredConversations = useMemo(() => conversations.filter((item) => (
    String(item.title || '').toLocaleLowerCase().includes(searchTerm.trim().toLocaleLowerCase())
  )), [conversations, searchTerm]);
  const pinnedConversations = filteredConversations.filter(isPinned);
  const regularGroups = filteredConversations.filter((item) => !isPinned(item))
    .reduce((groups, item) => {
      const label = conversationGroup(item.updated_at || item.created_at, locale, t);
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(item);
      return groups;
    }, new Map());

  const createNewChat = async () => {
    if (busy) return;
    setIsCreatingConversation(true);
    try {
      const data = await request('/conversations', { method: 'POST', body: JSON.stringify({ language: locale }) });
      const conversationId = data.conversation.id;
      setActiveConversationMenuId(null);
      const [, loaded] = await Promise.all([loadConversations(), loadMessages(conversationId)]);
      if (loaded) {
        drafts.current.set(activeConversationId, input);
        setInput('');
        setCanJump(false);
        if (showingSchedule) navigate('/chat');
      }
    } catch (error) {
      if (!handleSessionError(error)) notify(apiErrorMessage(error, locale, t('actionFailed')), 'error');
    } finally {
      setIsCreatingConversation(false);
    }
  };

  const selectConversation = async (id) => {
    if (busy) return;
    if (id !== activeConversationId) {
      drafts.current.set(activeConversationId, input);
      if (!await loadMessages(id)) return;
      setInput(drafts.current.get(id) || '');
      setCanJump(false);
    }
    setMobileNavOpen(false);
    if (showingSchedule) navigate('/chat');
  };

  const handleSend = async (rawText = input, retryOf = null) => {
    const text = String(rawText || '').trim();
    if (!text || busy) return;

    setIsLoading(true);
    setToast(null);
    setCanJump(false);
    keepAtEnd.current = true;
    let conversationId = activeConversationId;
    const clientId = retryOf || `pending-${crypto.randomUUID?.() ?? Date.now()}`;
    const sentAt = new Date().toISOString();
    const previousAttempt = retryOf && messages.find((message) => message.id === retryOf);
    const submittedStudyMode = previousAttempt?.studyMode ?? studyMode;
    const knownIds = previousAttempt?.knownIds
      ?? messages.filter((message) => !message.pending && !message.deliveryFailed).map((message) => message.id);
    let postStarted = Boolean(previousAttempt?.postStarted);
    if (!retryOf) setInput('');

    try {
      if (postStarted && conversationId) {
        // A lost response can leave a committed message on the server.
        // Check the transcript before repeating a write.
        const latest = await request(`/conversations/${conversationId}`);
        if (!Array.isArray(latest.messages)) throw new Error('Missing conversation messages');
        const submitted = latest.messages.findIndex((message) =>
          message.role === 'user' && message.text === text && !knownIds.includes(message.id));
        if (submitted !== -1) {
          setMessages(latest.messages);
          if (latest.messages[submitted + 1]?.role !== 'bot') notify('replyNotReturned', 'error', true);
          await loadConversations();
          return;
        }
      }

      if (!conversationId) {
        const created = await request('/conversations', { method: 'POST', body: JSON.stringify({ language: locale }) });
        conversationId = created.conversation.id;
        setActiveConversationId(conversationId);
        setConversations((previous) => [created.conversation, ...previous]);
        const initial = await request(`/conversations/${conversationId}`).catch((error) => {
          if (handleSessionError(error)) throw error;
          return null;
        });
        if (initial && Array.isArray(initial.messages)) setMessages(initial.messages);
      }

      if (retryOf) {
        setMessages((previous) => previous.filter((message) => message.id !== retryOf));
      }
      setMessages((previous) => [...previous, {
        id: clientId, role: 'user', text, type: 'TEXT', created_at: sentAt, pending: true,
      }]);
      postStarted = true;
      const data = await request(`/conversations/${conversationId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ text, language: locale, study_mode: submittedStudyMode }),
      });
      if (!data.userMessage || !data.botMessage) throw new Error('Incomplete send response');
      const responseTime = new Date().toISOString();
      setMessages((previous) => [
        ...previous.filter((message) => message.id !== clientId),
        { ...data.userMessage, created_at: data.userMessage?.created_at || sentAt },
        { ...data.botMessage, created_at: data.botMessage?.created_at || responseTime },
      ]);
      await loadConversations();
    } catch (error) {
      if (handleSessionError(error)) return;
      const inputError = chatInputErrorKey(error);
      if (inputError) {
        setMessages((previous) => previous.filter((message) => message.id !== clientId));
        setInput((draft) => draft || text);
        notify(inputError, 'error', true);
        composerRef.current?.focus();
        return;
      }
      setMessages((previous) => {
        const failed = {
          id: clientId, role: 'user', text, type: 'TEXT', created_at: sentAt,
          deliveryFailed: true, knownIds, postStarted, studyMode: submittedStudyMode,
        };
        return previous.some((message) => message.id === clientId)
          ? previous.map((message) => message.id === clientId ? failed : message)
          : [...previous, failed];
      });
    } finally {
      setIsLoading(false);
    }
  };

  const updatePin = async (conversation) => {
    const nextPin = !isPinned(conversation);
    setActiveConversationMenuId(null);
    try {
      const data = await request(`/conversations/${conversation.id}/pin`, {
        method: 'PATCH', body: JSON.stringify({ isPinned: nextPin }),
      });
      setConversations((previous) => previous.map((item) => item.id === conversation.id
        ? { ...item, ...data.conversation }
        : item));
      notify(t('pinnedToast'));
    } catch (error) {
      if (!handleSessionError(error)) notify(apiErrorMessage(error, locale, t('actionFailed')), 'error');
    }
  };

  const startRename = (conversation, trigger) => {
    conversationTrigger.current = trigger;
    setActiveConversationMenuId(null);
    setRenameValue(conversation.title || '');
    setDialogError('');
    setDialog({ type: 'rename', id: conversation.id });
  };

  const saveRename = async (event) => {
    event.preventDefault();
    const cleanTitle = renameValue.trim();
    if (!cleanTitle || dialogBusy) return;
    setDialogBusy(true);
    setDialogError('');
    try {
      const data = await request(`/conversations/${dialog.id}/title`, {
        method: 'PATCH', body: JSON.stringify({ title: cleanTitle }),
      });
      setConversations((previous) => previous.map((item) => item.id === dialog.id
        ? { ...item, title: data.conversation?.title || cleanTitle }
        : item));
      closeConversationDialog(true);
      notify(t('renamed'));
    } catch (error) {
      if (!handleSessionError(error)) setDialogError('actionFailed');
    } finally {
      setDialogBusy(false);
    }
  };

  const deleteConversation = async () => {
    const conversationId = dialog?.id;
    if (!conversationId || dialogBusy) return;
    setDialogBusy(true);
    setDialogError('');
    try {
      await request(`/conversations/${conversationId}`, { method: 'DELETE' });
      const remaining = conversations.filter((item) => item.id !== conversationId);
      setConversations(remaining);
      closeConversationDialog(true);
      setActiveConversationMenuId(null);
      notify(t('deleted'));
      if (activeConversationId === conversationId) {
        drafts.current.delete(conversationId);
        setActiveConversationId(null);
        setMessages([]);
        setInput('');
        if (remaining.length && await loadMessages(remaining[0].id)) {
          setInput(drafts.current.get(remaining[0].id) || '');
        }
      }
    } catch (error) {
      if (!handleSessionError(error)) setDialogError('actionFailed');
    } finally {
      setDialogBusy(false);
    }
  };

  const verifyPortal = async (password) => {
    setPortalBusy(true);
    setPortalError('');
    try {
      const data = await request('/portal/authenticate', {
        method: 'POST',
        body: JSON.stringify({ password }),
      });
      const serverStudent = data.student || {};
      const updatedStudent = {
        ...student,
        mssv: serverStudent.mssv || data.mssv || student?.mssv,
        display_name: serverStudent.display_name || data.ho_ten || student?.display_name,
        faculty: serverStudent.faculty ?? data.nganh ?? student?.faculty,
        portal_verified: Number(serverStudent.portal_verified ?? data.verified ?? 0),
      };
      setStudent(updatedStudent);
      setLoginMethod('portal');
      updateAccess(data);
      setPortalDialog(false);
      notify('verificationSuccess', 'success', true);
    } catch (error) {
      if (handleSessionError(error, true)) return;
      const code = error?.payload?.code;
      const message = {
        portal_invalid_credentials: 'portalInvalidCredentials',
        portal_identity_mismatch: 'portalIdentityMismatch',
        portal_unavailable: 'portalUnavailable',
        portal_maintenance: 'maintenanceVerify',
      }[code] || 'verificationFailed';
      setPortalError(message);
    } finally {
      setPortalBusy(false);
    }
  };

  const startPortalVerification = () => {
    setShowUserMenu(false);
    setMobileNavOpen(false);
    setPortalError('');
    setAccessDecisionError('');
    setPortalDialog(true);
  };

  const applyAccessDecision = async (accept) => {
    if (accessDecisionBusy || !accessDecision) return;
    const syncing = accessDecision === 'sync';
    setAccessDecisionBusy(true);
    setAccessDecisionError('');
    try {
      const data = await request(syncing ? '/portal/password-sync' : '/auth/guest/transfer', {
        method: 'POST', body: JSON.stringify(syncing ? { confirm: accept } : { save: accept, language: locale }),
      });
      if (syncing) {
        setPasswordSyncPending(false);
        if (accept) setPasswordSyncRequired(false);
        notify(accept ? 'passwordSyncDone' : 'passwordSyncDeferred', 'success', true);
      } else {
        setGuestTransferPending(false);
        if (accept && data.conversationId) {
          await loadConversations();
          await loadMessages(data.conversationId);
          if (showingSchedule) navigate('/chat');
          notify('guestTransferDone', 'success', true);
        } else if (accept) {
          notify('guestTransferExpired', 'error', true);
        }
      }
    } catch (error) {
      if (handleSessionError(error)) return;
      if (error.payload?.code === 'password_sync_expired') {
        setPasswordSyncPending(false);
        setPortalDialog(true);
        setPortalError('passwordSyncExpired');
      } else {
        setAccessDecisionError('actionFailed');
      }
    } finally {
      setAccessDecisionBusy(false);
    }
  };

  const submitPortalPassword = (event) => {
    event.preventDefault();
    if (maintenance) return;
    const form = event.currentTarget;
    const password = new FormData(form).get('portalPassword');
    form.reset();
    void verifyPortal(password);
  };

  const handleLogout = async () => {
    setLogoutBusy(true);
    try {
      await request('/auth/logout', { method: 'POST' });
      navigate('/', { replace: true });
    } catch (error) {
      if (!handleSessionError(error)) notify('logoutFailed', 'error', true);
      setLogoutBusy(false);
    }
  };

  const copyMessage = useCallback(async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      notify(t('copied'));
    } catch {
      notify(t('actionFailed'), 'error');
    }
  }, [notify, t]);

  const submitOnEnter = (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      handleSend();
    }
  };

  const sidebarContent = (
    <>
        <div className="sidebar-brand-row">
          <Brand />
          {isMobile && <button data-dialog-focus className="icon-button mobile-close-nav" aria-label={t('close')} onClick={() => setMobileNavOpen(false)}><X size={20} /></button>}
        </div>

        <nav className="workspace-nav" aria-label={t('workspaceNavigation')}>
          <NavLink to="/chat" end onClick={() => setMobileNavOpen(false)}><MessageCircle size={18} aria-hidden="true" />{t('chatTab')}</NavLink>
          <NavLink to="/chat/lich-hoc" onClick={() => setMobileNavOpen(false)}><CalendarDays size={18} aria-hidden="true" />{t('scheduleTitle')}</NavLink>
        </nav>
        <button className="new-chat-button" onClick={createNewChat} disabled={busy}>
          {isCreatingConversation ? <span className="button-spinner" aria-hidden="true" /> : <Plus size={18} aria-hidden="true" />}
          <span>{isCreatingConversation ? t('creatingChat') : t('newChat')}</span>
        </button>

        <label className="history-search">
          <Search size={16} aria-hidden="true" />
          <input value={searchTerm} onChange={(event) => setSearchTerm(event.target.value)} placeholder={t('searchHistory')} aria-label={t('searchHistory')} />
          {searchTerm && <button type="button" onClick={() => setSearchTerm('')} aria-label={t('close')}><X size={14} /></button>}
        </label>

        <div className="history-list">
          <div className="sidebar-section-label">{t('history')}</div>
          {pinnedConversations.length > 0 && (
            <div className="conversation-group">
              <div className="conversation-group-heading"><Pin size={13} aria-hidden="true" /><span>{t('pinned')}</span></div>
              {pinnedConversations.map((conversation) => renderConversation(conversation))}
            </div>
          )}
          {[...regularGroups.entries()].map(([group, items]) => (
            <div className="conversation-group" key={group}>
              <div className="conversation-group-heading">{group}</div>
              {items.map((conversation) => renderConversation(conversation))}
            </div>
          ))}
          {!isBooting && filteredConversations.length === 0 && (
            <p className="history-empty">{searchTerm ? t('noSearchResults') : t('noHistory')}</p>
          )}
        </div>

        <div className="sidebar-account" ref={userMenuRef}>
          {showUserMenu && (
            <div className="account-popover">
              <div className="account-popover-heading">
                <div className="avatar avatar-small">{studentInitial(student)}</div>
                <div className="account-popover-identity">
                  <strong>{student?.display_name || t('student')}</strong>
                  <span>{student?.mssv || ''}</span>
                </div>
              </div>
              <div className={`portal-account-state ${isPortalVerified ? 'is-verified' : 'is-unverified'}`}>
                <span className="status-dot" />{isPortalVerified ? t('portalVerified') : t('portalNotVerified')}
              </div>
              {(!isPortalVerified || passwordSyncRequired) && (
                <button className="account-action" onClick={startPortalVerification} disabled={portalBusy}>
                  <ShieldCheck size={16} />{t(passwordSyncRequired ? 'passwordSyncTitle' : 'verifyPortal')}
                </button>
              )}
              <button className="account-action account-logout" onClick={handleLogout} disabled={logoutBusy}><LogOut size={16} />{t('logout')}</button>
            </div>
          )}
          <button className="account-trigger" onClick={() => setShowUserMenu((value) => !value)} aria-expanded={showUserMenu} aria-label={t('account')}>
            <div className="avatar">{studentInitial(student)}</div>
            <div className="account-trigger-copy">
              <strong>{student?.display_name || t('student')}</strong>
              <span>{student?.mssv || ''}{student?.faculty ? ` · ${student.faculty}` : ''}</span>
            </div>
            <ChevronDown size={17} className={showUserMenu ? 'chevron-open' : ''} aria-hidden="true" />
          </button>
        </div>
    </>
  );

  const isNewChat = !messages.length
    || (messages.length === 1 && messages[0].role !== 'user' && messages[0].type === 'TEXT');

  function toggleTheme() {
    const next = isDarkTheme ? 'light' : 'dark';
    setTheme(next);
    try {
      localStorage.setItem(themeStorageKey, next);
    } catch {
      // The theme still applies in this tab.
    }
  }

  return (
    <main className="chat-app-shell" data-theme={theme}>
      {isMobile ? mobileNavOpen && (
        <Dialog id="workspace-drawer" className="workspace-drawer" labelledBy="workspace-drawer-title" onClose={() => setMobileNavOpen(false)}>
          <h2 id="workspace-drawer-title" className="sr-only">{t('workspaceNavigation')}</h2>
          {sidebarContent}
        </Dialog>
      ) : <aside className="chat-sidebar" aria-label={t('workspaceNavigation')}>{sidebarContent}</aside>}
      <section className="chat-main">
        <header className="chat-header">
          <div className="chat-header-left">
            {isMobile && <button ref={mobileMenuTrigger} className="icon-button mobile-menu-button" onClick={() => setMobileNavOpen(true)} aria-label={t('menu')} aria-haspopup="dialog" aria-expanded={mobileNavOpen}><Menu size={21} /></button>}
            <div className="chat-title-wrap">
              <h1 title={showingSchedule ? t('scheduleTitle') : title}>{showingSchedule ? t('scheduleTitle') : title}</h1>
            </div>
          </div>
          <div className="chat-header-actions">
            <div className={`connection-chip connection-${serverState}`} role="status" aria-label={serverState === 'online' ? t('serverOnline') : serverState === 'offline' ? t('serverOffline') : t('serverChecking')}>
              {serverState === 'online' ? <Wifi size={14} aria-hidden="true" /> : serverState === 'offline' ? <WifiOff size={14} aria-hidden="true" /> : <span className="status-spinner" />}
              <span>{serverState === 'online' ? t('serverOnline') : serverState === 'offline' ? t('serverOffline') : t('serverChecking')}</span>
            </div>
            {isMobile && <NavLink end to={showingSchedule ? '/chat' : '/chat/lich-hoc'} className="icon-button header-route" aria-label={t(showingSchedule ? 'chatTab' : 'scheduleTitle')}>
              {showingSchedule ? <MessageCircle size={20} aria-hidden="true" /> : <CalendarDays size={20} aria-hidden="true" />}
            </NavLink>}
            <button
              type="button"
              className="icon-button chat-theme-toggle"
              aria-label={t('darkTheme')}
              aria-pressed={isDarkTheme}
              title={t(isDarkTheme ? 'switchToLightTheme' : 'switchToDarkTheme')}
              onClick={toggleTheme}
            >
              {isDarkTheme ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
            </button>
            <button className="language-switch chat-language-switch" onClick={() => setLocale(locale === 'vi' ? 'en' : 'vi')} aria-label={t('switchLanguage')} title={t('language')}>
              <Globe2 size={15} aria-hidden="true" />{locale === 'vi' ? 'EN' : 'VI'}
            </button>
          </div>
        </header>

        {maintenance && <PortalMaintenanceNotice hint="maintenanceChat" />}
        {!maintenance && loginMethod === 'fallback' && (
          <p className="auth-notice login-fallback-notice" role="status">{t('fallbackNotice')}</p>
        )}
        {showingSchedule ? (
          <ScheduleView request={request} verified={isPortalVerified} verifying={portalBusy}
            maintenance={maintenance} fallback={loginMethod === 'fallback'}
            onVerify={startPortalVerification} onSessionError={handleSessionError} />
        ) : <>
        <div className="conversation-scroll" ref={conversationScrollRef} aria-label={t('history')}
          onScroll={(event) => {
            const list = event.currentTarget;
            const atEnd = list.scrollHeight - list.clientHeight - list.scrollTop < 96;
            keepAtEnd.current = atEnd;
            setCanJump(!atEnd);
          }}
        >
          {isBooting || isMessagesLoading ? (
            <div className="loading-state" role="status"><span className="button-spinner" aria-hidden="true" />{t('loadingHistory')}</div>
          ) : isNewChat ? (
            <div className="welcome-state">
              <div className="welcome-emblem"><BookOpen size={29} aria-hidden="true" /></div>
              <h2>{t('emptyTitle')}</h2>
              <p>{t('emptySubtitle')}</p>
              <div className="quick-prompt-grid">
                {suggestedPrompts.map(([key, icon]) => {
                  const PromptIcon = icon;
                  return (
                    <button className="quick-prompt-card" key={key} disabled={busy}
                      onClick={() => { setInput((draft) => draft.trim() ? draft + '\n' + t(key + 'Example') : t(key + 'Example')); composerRef.current?.focus(); }}
                    >
                      <span><PromptIcon size={19} aria-hidden="true" /></span>
                      <strong>{t(key)}</strong>
                      <ArrowUpRight className="quick-prompt-arrow" size={17} aria-hidden="true" />
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="message-list" aria-live="polite" aria-relevant="additions text">
              {messages.map((message, index) => {
                const isUser = message.role === 'user';
                const sources = Array.isArray(message.sources) ? message.sources : (Array.isArray(message.data?.sources) ? message.data.sources : []);
                const timestamp = messageTime(message.created_at, locale);
                return (
                  <article className={`message-row ${isUser ? 'message-row-user' : 'message-row-assistant'} ${message.type === 'TABLE' ? 'message-row-schedule' : ''}`} key={message.id || `${message.role}-${index}`}>
                    {!isUser && <div className="assistant-avatar"><img src={uthLogo} alt="" /></div>}
                    <div className="message-column">
                      <div className={`message-meta ${isUser ? 'message-meta-user' : ''}`}>
                        <span>{isUser ? t('you') : t('assistant')}</span>
                        {timestamp && <time dateTime={message.created_at}>{timestamp}</time>}
                        {message.deliveryFailed && <span className="message-failed-label">{t('failedDelivery')}</span>}
                      </div>
                      <div className={`message-bubble ${isUser ? 'message-bubble-user' : 'message-bubble-assistant'} ${message.pending ? 'message-bubble-pending' : ''}`}>
                        <MessageContent text={message.text} plain={isUser} onCopy={copyMessage} copyLabel={t('copy')} />
                        {message.type === 'TABLE' && <ScheduleTable data={message.data} />}
                      </div>
                      {!isUser && message.text && (
                        <div className="message-tools">
                          {message.type === 'TABLE' && <span className="message-source-pill"><CalendarDays size={13} />{t('sourcePortal')}</span>}
                          {sources.filter(Boolean).map((source, sourceIndex) => {
                            const label = typeof source === 'string' ? source
                              : [source.title || source.name || t('sources'), source.locator].filter(Boolean).join(' · ');
                            const href = typeof source === 'object' ? source.url : '';
                            const detail = typeof source === 'object'
                              ? [source.issuer, source.documentNumber, source.applicability].filter(Boolean).join(' · ') : '';
                            if (href && /^https?:\/\//i.test(href)) return <a className="message-source-link" href={href} target="_blank" rel="noreferrer noopener" title={detail || label} key={`${href}-${sourceIndex}`}>{label}</a>;
                            return <span className="message-source-pill" key={`${label}-${sourceIndex}`}>{label}</span>;
                          })}
                          <button className="message-tool-button" onClick={() => copyMessage(message.text)} aria-label={t('copy')} title={t('copy')}><Copy size={15} aria-hidden="true" /><span>{t('copy')}</span></button>
                        </div>
                      )}
                      {message.deliveryFailed && (
                        <div className="delivery-actions">
                          <button className="message-tool-button retry-button" disabled={busy} onClick={() => handleSend(message.text, message.id)}>{t('retry')}</button>
                          <button className="message-tool-button" disabled={busy || Boolean(input.trim())} onClick={() => {
                            setInput(message.text);
                            setStudyMode(message.studyMode ?? 'auto');
                            setMessages((previous) => previous.filter((item) => item.id !== message.id));
                            composerRef.current?.focus();
                          }}>{t('editMessage')}</button>
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
              {isLoading && <div className="assistant-typing"><div className="assistant-avatar"><img src={uthLogo} alt="" /></div><div className="typing-bubble" aria-hidden="true"><span /><span /><span /></div><span className="typing-label">{t('sending')}</span></div>}
            </div>
          )}
        </div>

        <footer className="composer-area">
          {canJump && <button className="jump-latest button-secondary" onClick={() => {
            keepAtEnd.current = true;
            scrollToLatest(conversationScrollRef.current);
            setCanJump(false);
          }}><ArrowDown size={16} aria-hidden="true" />{t('scrollLatest')}</button>}
          <StudyModeSelect value={studyMode} onChange={setStudyMode} disabled={busy} />
          <form className="composer-shell" onSubmit={(event) => { event.preventDefault(); handleSend(); }}>
            <textarea
              ref={composerRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={submitOnEnter}
              placeholder={t('chatPlaceholder')}
              rows={1}
              aria-label={t('chatPlaceholder')}
              aria-describedby="chat-privacy-hint"
              disabled={isCreatingConversation || isMessagesLoading || isBooting}
            />
            <button className="send-button" type="submit" disabled={busy || !input.trim()} aria-label={t('send')} title={t('send')}>
              <Send size={18} aria-hidden="true" />
            </button>
          </form>
          <div className="composer-hints"><span>{t('pressEnter')}</span><span>{t('aiDisclaimer')}</span></div>
          <p className="composer-privacy-hint" id="chat-privacy-hint">{t('chatPrivacyHint')}</p>
        </footer>
        </>}
      </section>

      {toast && <div className={`toast toast-${toast.kind}`} role={toast.kind === 'error' ? 'alert' : 'status'} aria-live={toast.kind === 'error' ? 'assertive' : 'polite'}>
        <span className="toast-indicator" aria-hidden="true">{toast.kind === 'error' ? '!' : <Check size={15} />}</span><span>{toast.localizedKey ? t(toast.text) : toast.text}</span>
        <button onClick={() => setToast(null)} aria-label={t('close')}><X size={15} /></button>
      </div>}

      {portalDialog && <Dialog onClose={() => !portalBusy && setPortalDialog(false)} labelledBy="portal-heading">
        <div className="dialog-icon"><ShieldCheck size={19} /></div>
        <h2 id="portal-heading">{t('verifyPortal')}</h2>
        {maintenance && <PortalMaintenanceNotice hint="maintenanceVerify" />}
        <form onSubmit={submitPortalPassword}>
          <label className="dialog-label" htmlFor="verify-portal-password">{t('portalPassword')}</label>
          <input id="verify-portal-password" name="portalPassword" type="password" className="dialog-input" data-dialog-focus autoComplete="off" required maxLength={1024} disabled={portalBusy || maintenance} />
          {portalError && !maintenance && portalError !== 'maintenanceVerify' && (
            <p className="form-error" role="alert">{t(portalError)}</p>
          )}
          <div className="dialog-actions">
            <button type="button" className="button-secondary" onClick={() => setPortalDialog(false)} disabled={portalBusy}>{t('cancel')}</button>
            <button type="submit" className="button-primary" disabled={portalBusy || maintenance}>{t(portalBusy ? 'verifyingPortal' : 'verifyPortal')}</button>
          </div>
        </form>
      </Dialog>}

      {accessDecision && <Dialog key={accessDecision} onClose={() => {}} labelledBy="access-decision-heading">
        <div className="dialog-icon"><ShieldCheck size={19} /></div>
        <h2 id="access-decision-heading">{t(accessDecision === 'sync' ? 'passwordSyncTitle' : 'guestTransferTitle')}</h2>
        <p className="dialog-description">{t(accessDecision === 'sync' ? 'passwordSyncHint' : 'guestTransferHint')}</p>
        {accessDecisionError && <p className="form-error" role="alert">{t(accessDecisionError)}</p>}
        <div className="dialog-actions">
          <button type="button" data-dialog-focus className="button-secondary" disabled={accessDecisionBusy} onClick={() => applyAccessDecision(false)}>
            {t(accessDecision === 'sync' ? 'passwordSyncLater' : 'guestTransferDiscard')}
          </button>
          <button type="button" className="button-primary" disabled={accessDecisionBusy} onClick={() => applyAccessDecision(true)}>
            {t(accessDecision === 'sync' ? 'passwordSyncConfirm' : 'guestTransferSave')}
          </button>
        </div>
      </Dialog>}

      {dialog?.type === 'rename' && <Dialog onClose={() => closeConversationDialog()} labelledBy="rename-heading">
        <div className="dialog-icon"><Pencil size={19} /></div>
        <h2 id="rename-heading">{t('rename')}</h2>
        <form onSubmit={saveRename}>
          <label className="dialog-label" htmlFor="rename-conversation">{t('renamePlaceholder')}</label>
          <input id="rename-conversation" data-dialog-focus className="dialog-input" value={renameValue} maxLength={120} disabled={dialogBusy} onChange={(event) => setRenameValue(event.target.value)} />
          {dialogError && <p className="form-error" role="alert">{t(dialogError)}</p>}
          <div className="dialog-actions"><button type="button" className="button-secondary" disabled={dialogBusy} onClick={() => closeConversationDialog()}>{t('cancel')}</button><button type="submit" className="button-primary" disabled={dialogBusy || !renameValue.trim()}>{t('save')}</button></div>
        </form>
      </Dialog>}

      {dialog?.type === 'delete' && <Dialog onClose={() => closeConversationDialog()} labelledBy="delete-heading">
        <div className="dialog-icon dialog-icon-danger"><Trash2 size={19} /></div>
        <h2 id="delete-heading">{t('confirmDelete')}</h2>
        <p className="dialog-description">{t('deleteHint')}</p>
        {dialogError && <p className="form-error" role="alert">{t(dialogError)}</p>}
        <div className="dialog-actions"><button data-dialog-focus className="button-secondary" disabled={dialogBusy} onClick={() => closeConversationDialog()}>{t('cancel')}</button><button className="button-danger" disabled={dialogBusy} onClick={deleteConversation}>{t('delete')}</button></div>
      </Dialog>}
    </main>
  );

  function closeConversationDialog(force = false) {
    if (dialogBusy && !force) return;
    setDialog(null);
    requestAnimationFrame(() => {
      const target = conversationTrigger.current;
      if (target?.isConnected) target.focus();
      else mobileMenuTrigger.current?.focus();
    });
  }

  function renderConversation(conversation) {
    const active = activeConversationId === conversation.id;
    const pinned = Boolean(Number(conversation.is_pinned || 0));
    return (
      <div className={`conversation-item ${active ? 'conversation-item-active' : ''}`} key={conversation.id}>
        <button className="conversation-select" onClick={() => selectConversation(conversation.id)} disabled={busy} aria-current={active && !showingSchedule ? 'true' : undefined} title={displayConversationTitle(conversation.title, t)}>
          <MessageCircle size={16} aria-hidden="true" />
          <span className="conversation-title">{displayConversationTitle(conversation.title, t)}</span>
          {pinned && <Pin size={13} className="conversation-pin-indicator" aria-label={t('pinned')} />}
        </button>
        <div className="conversation-menu-wrap">
          <button className="conversation-menu-trigger" data-menu-trigger disabled={busy} aria-label={t('menuOptions')} aria-expanded={activeConversationMenuId === conversation.id} onClick={() => setActiveConversationMenuId((previous) => previous === conversation.id ? null : conversation.id)}>
            <MoreHorizontal size={17} />
          </button>
          {activeConversationMenuId === conversation.id && <div className="conversation-menu" data-conversation-menu>
            <button onClick={() => updatePin(conversation)}><Pin size={15} />{pinned ? (locale === 'en' ? 'Unpin' : 'Bỏ ghim') : (locale === 'en' ? 'Pin' : 'Ghim')}</button>
            <button onClick={(event) => startRename(conversation, event.currentTarget.closest('.conversation-menu-wrap').querySelector('[data-menu-trigger]'))}><Pencil size={15} />{t('rename')}</button>
            <button className="menu-danger" onClick={(event) => {
              conversationTrigger.current = event.currentTarget.closest('.conversation-menu-wrap').querySelector('[data-menu-trigger]');
              setActiveConversationMenuId(null);
              setDialogError('');
              setDialog({ type: 'delete', id: conversation.id });
            }}><Trash2 size={15} />{t('delete')}</button>
          </div>}
        </div>
      </div>
    );
  }
}
