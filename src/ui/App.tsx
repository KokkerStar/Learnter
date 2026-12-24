import { useEffect, useRef, useState } from 'react';
import type { AppServices } from '../app/index.ts';
import type { StudySession } from '../domain/index.ts';
import { ActivityPage } from './activity/ActivityPage.tsx';
import { AppServicesContext, useAppServices } from './appServices.ts';
import { Dialog } from './common/Dialog.tsx';
import { DataPage } from './data/DataPage.tsx';
import { WeeklyGoalsPage } from './goals/WeeklyGoalsPage.tsx';
import { StartSessionCard } from './home/StartSessionCard.tsx';
import { replaceRoute, useRoute } from './navigation.ts';
import { SubjectNotesView } from './notes/SubjectNotesView.tsx';
import { AddSessionPanel } from './sessions/AddSessionPanel.tsx';
import { SessionsPage } from './sessions/SessionsPage.tsx';
import { SubjectView } from './subject/SubjectView.tsx';
import { SubjectsPage } from './subjects/SubjectsPage.tsx';
import { useSubjectList } from './subjects/useSubjectList.ts';
import { SummaryPage } from './summary/SummaryPage.tsx';
import { ThemeContext } from './theme/ThemeContext.ts';
import { ThemeSettings } from './theme/ThemeSettings.tsx';
import type { ThemeController } from './theme/theme.ts';
import { ActiveSessionBar } from './timer/ActiveSessionBar.tsx';

type AppProps = {
  services: AppServices;
  theme?: ThemeController;
};

type OpenPanel = 'add' | 'history' | 'settings' | null;

const SETTINGS_ICON = (
  <svg
    width="20"
    height="20"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
  </svg>
);

function AppShell() {
  const { timer, sessions } = useAppServices();
  const route = useRoute();
  const { subjects, loaded: subjectsLoaded } = useSubjectList();

  const [openPanel, setOpenPanel] = useState<OpenPanel>(null);
  const [addMounted, setAddMounted] = useState(false);
  const [status, setStatus] = useState('');
  const [activeSession, setActiveSession] = useState<StudySession | undefined>(undefined);
  const [activeLoaded, setActiveLoaded] = useState(false);

  const mainRef = useRef<HTMLElement>(null);
  const homeHeadingRef = useRef<HTMLHeadingElement>(null);
  const prevViewRef = useRef(route.view);
  const prevOpenPanelRef = useRef<OpenPanel>(null);
  const settingsOpenerRef = useRef<Element | null>(null);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function loadActive() {
      const seq = ++requestSeq;
      void timer
        .getActive()
        .then((active) => {
          if (!cancelled && seq === requestSeq) {
            setActiveSession(active);
            setActiveLoaded(true);
          }
        })
        .catch(() => {
          if (!cancelled && seq === requestSeq) {
            setActiveLoaded(true);
          }
        });
    }

    loadActive();
    const unsubscribe = sessions.subscribe(loadActive);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [timer, sessions]);

  const routeSubject =
    route.view === 'home' ? undefined : subjects.find((item) => item.id === route.subjectId);
  const hasActiveSessionForRoute =
    route.view === 'subject' && activeSession?.subjectId === route.subjectId;
  const isValidSubjectRoute =
    routeSubject !== undefined &&
    (route.view === 'notes' || routeSubject.archivedAt === undefined || hasActiveSessionForRoute);

  useEffect(() => {
    if (route.view !== 'home' && subjectsLoaded && activeLoaded && !isValidSubjectRoute) {
      replaceRoute({ view: 'home' });
    }
  }, [route.view, subjectsLoaded, activeLoaded, isValidSubjectRoute]);

  useEffect(() => {
    if (prevViewRef.current !== 'home' && route.view === 'home') {
      window.scrollTo(0, 0);
      if (openPanel === null) {
        homeHeadingRef.current?.focus();
      }
    }
    prevViewRef.current = route.view;
  }, [route.view, openPanel]);

  useEffect(() => {
    const wasSettings = prevOpenPanelRef.current === 'settings';
    prevOpenPanelRef.current = openPanel;

    if (!wasSettings || openPanel !== null) {
      return;
    }

    const opener = settingsOpenerRef.current;
    settingsOpenerRef.current = null;

    if (opener && !opener.isConnected) {
      const startSessionButton = mainRef.current?.querySelector<HTMLButtonElement>(
        'section[aria-labelledby="home-session-heading"] button',
      );
      if (startSessionButton) {
        startSessionButton.focus();
      } else {
        homeHeadingRef.current?.focus();
      }
    }
  }, [openPanel]);

  function close() {
    setOpenPanel(null);
  }

  function openAdd() {
    setStatus('');
    setAddMounted(true);
    setOpenPanel('add');
  }

  function openHistory() {
    setOpenPanel('history');
  }

  function openSettings() {
    settingsOpenerRef.current = document.activeElement;
    setOpenPanel('settings');
  }

  function handleAdded() {
    setStatus('Dodano sesję.');
    setOpenPanel(null);
  }

  const defaultSubjectId =
    routeSubject !== undefined && routeSubject.archivedAt === undefined
      ? routeSubject.id
      : undefined;

  return (
    <main ref={mainRef} className="app-shell">
      <header className="app-header">
        <div className="app-header-row">
          <h1 ref={homeHeadingRef} className="app-title" tabIndex={-1}>
            Learnter
          </h1>
          <div className="app-actions">
            <button
              className="btn btn-primary"
              type="button"
              aria-label="Dodaj sesję"
              aria-haspopup="dialog"
              onClick={openAdd}
            >
              Dodaj
            </button>
            <button
              className="btn btn-secondary"
              type="button"
              aria-haspopup="dialog"
              onClick={openHistory}
            >
              Historia
            </button>
            <button
              className="btn btn-secondary app-icon-btn"
              type="button"
              aria-label="Ustawienia"
              aria-haspopup="dialog"
              onClick={openSettings}
            >
              {SETTINGS_ICON}
            </button>
          </div>
        </div>
        <p className="app-status" role="status">
          {status}
        </p>
      </header>
      {route.view !== 'home' ? (
        <ActiveSessionBar
          hideForSubjectId={route.view === 'subject' ? route.subjectId : undefined}
        />
      ) : null}
      <div className="app-content">
        {route.view === 'home' ? (
          <>
            <ActivityPage />
            <StartSessionCard onAddSubject={openSettings} />
            <div className="app-secondary">
              <WeeklyGoalsPage />
              <SummaryPage />
            </div>
          </>
        ) : !isValidSubjectRoute ? null : route.view === 'notes' ? (
          <SubjectNotesView key={routeSubject.id} subject={routeSubject} />
        ) : (
          <SubjectView subjectId={route.subjectId} />
        )}
      </div>
      <Dialog
        open={openPanel === 'add'}
        title="Dodaj sesję"
        labelledBy="add-session-heading"
        initialFocus="select"
        onClose={close}
      >
        {addMounted ? (
          <AddSessionPanel
            open={openPanel === 'add'}
            defaultSubjectId={defaultSubjectId}
            onAdded={handleAdded}
            onCancel={close}
          />
        ) : null}
      </Dialog>
      <Dialog
        open={openPanel === 'history'}
        title="Historia sesji"
        labelledBy="sessions-heading"
        onClose={close}
      >
        <SessionsPage />
      </Dialog>
      <Dialog
        open={openPanel === 'settings'}
        title="Ustawienia"
        labelledBy="settings-heading"
        initialFocus="input"
        onClose={close}
      >
        <div className="settings-panel">
          <SubjectsPage onNavigate={close} />
          <DataPage />
          <ThemeSettings />
        </div>
      </Dialog>
    </main>
  );
}

export function App({ services, theme }: AppProps) {
  return (
    <ThemeContext value={theme ?? null}>
      <AppServicesContext value={services}>
        <AppShell />
      </AppServicesContext>
    </ThemeContext>
  );
}
