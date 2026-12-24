import type React from 'react';
import { useEffect, useReducer, useRef, useState } from 'react';
import type { SessionService } from '../../app/index.ts';
import { effectiveMs, timerState, type StudySession, type Subject } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { Dialog } from '../common/Dialog.tsx';
import { formatClock } from '../format.ts';
import { routeHref } from '../navigation.ts';
import { useSubjectList } from '../subjects/useSubjectList.ts';
import { NotesDialog } from './NotesDialog.tsx';
import { QuickTopicDialog } from './QuickTopicDialog.tsx';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';
const EMPTY_SUBJECTS_MESSAGE = 'Dodaj przedmiot, aby zacząć.';
const START_ERROR_MESSAGE = 'Nie udało się rozpocząć sesji.';
const UNKNOWN_SUBJECT_LABEL = 'Nieznany przedmiot';
const UNKNOWN_SUBJECT_COLOR = 'var(--border-strong)';

type StartSessionCardProps = {
  onAddSubject: () => void;
};

function goToSubject(subjectId: string) {
  window.location.hash = routeHref({ view: 'subject', subjectId });
}

async function resolveDefaultSubjectId(
  activeSubjects: Subject[],
  sessions: Pick<SessionService, 'listRecent'>,
  activeSession?: StudySession,
): Promise<string | null> {
  if (activeSession && activeSubjects.some((item) => item.id === activeSession.subjectId)) {
    return activeSession.subjectId;
  }

  const fallbackId = activeSubjects[0]?.id ?? null;
  try {
    const [last] = await sessions.listRecent(1);
    if (last && activeSubjects.some((item) => item.id === last.subjectId)) {
      return last.subjectId;
    }
  } catch {
    // Fall back to the first active subject.
  }
  return fallbackId;
}

export function StartSessionCard({ onAddSubject }: StartSessionCardProps): React.JSX.Element {
  const { timer, sessions, now } = useAppServices();
  const { subjects, loaded: subjectsLoaded, error: subjectsLoadError } = useSubjectList();

  const [active, setActive] = useState<StudySession | undefined>(undefined);
  const [activeLoaded, setActiveLoaded] = useState(false);
  const [open, setOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [topicOpen, setTopicOpen] = useState(false);
  const [topicDefaultId, setTopicDefaultId] = useState<string | null>(null);
  const [topicStatus, setTopicStatus] = useState<string | null>(null);
  const [notesOpen, setNotesOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [optionsMounted, setOptionsMounted] = useState(false);
  const [startError, setStartError] = useState(false);
  const [, forceTick] = useReducer((count: number) => count + 1, 0);
  const openingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void timer
        .getActive()
        .then((session) => {
          if (!cancelled && seq === requestSeq) {
            setActive(session);
            setActiveLoaded(true);
          }
        })
        .catch(() => {
          if (!cancelled && seq === requestSeq) {
            setActiveLoaded(true);
          }
        });
    }

    load();
    const unsubscribe = sessions.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [timer, sessions]);

  const state = timerState(active);
  const isRunning = active !== undefined && state !== 'idle';
  const shouldTick = isRunning && state === 'running';

  useEffect(() => {
    if (!shouldTick) {
      return;
    }
    const intervalId = setInterval(() => {
      forceTick();
    }, 1000);

    return () => {
      clearInterval(intervalId);
    };
  }, [shouldTick]);

  const activeSubjects = subjects.filter((item) => item.archivedAt === undefined);
  const selectedSubject = activeSubjects.find((item) => item.id === selectedId);

  async function openDialog() {
    if (openingRef.current) {
      return;
    }
    openingRef.current = true;
    setTopicStatus(null);

    const defaultId = await resolveDefaultSubjectId(activeSubjects, sessions);

    openingRef.current = false;
    setSelectedId(defaultId);
    setStartError(false);
    setOptionsMounted(true);
    setOpen(true);
  }

  function closeDialog() {
    setOpen(false);
  }

  async function openTopicDialog() {
    if (openingRef.current) {
      return;
    }
    openingRef.current = true;
    setTopicStatus(null);

    const defaultId = await resolveDefaultSubjectId(
      activeSubjects,
      sessions,
      isRunning ? active : undefined,
    );

    openingRef.current = false;
    setTopicDefaultId(defaultId);
    setTopicOpen(true);
  }

  function closeTopicDialog() {
    setTopicOpen(false);
  }

  function openNotesDialog() {
    setTopicStatus(null);
    setNotesOpen(true);
  }

  function closeNotesDialog() {
    setNotesOpen(false);
  }

  function handleTopicSaved(subject: Subject) {
    setTopicStatus(`Zapisano notatkę: ${subject.name}.`);
  }

  async function handleStart() {
    if (!selectedSubject) {
      return;
    }
    setBusy(true);
    setStartError(false);
    try {
      const result = await timer.start(selectedSubject.id);
      if (result.ok) {
        setOpen(false);
        goToSubject(selectedSubject.id);
      } else {
        setStartError(true);
      }
    } catch {
      setStartError(true);
    } finally {
      setBusy(false);
    }
  }

  function handleOpenSubject() {
    if (!selectedSubject) {
      return;
    }
    setOpen(false);
    goToSubject(selectedSubject.id);
  }

  let runningSubject: Subject | undefined;
  if (isRunning) {
    runningSubject = subjects.find((item) => item.id === active.subjectId);
  }

  const ready = subjectsLoaded && activeLoaded;

  return (
    <section className="start-session-section" aria-labelledby="home-session-heading">
      <h2 className="section-heading" id="home-session-heading">
        Sesja
      </h2>

      {subjectsLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {ready ? (
        <div className="start-session-card">
          {isRunning ? (
            <div className="start-session-running">
              <span className="start-session-info">
                <span
                  className="subject-color-dot"
                  aria-hidden="true"
                  style={{ backgroundColor: runningSubject?.color ?? UNKNOWN_SUBJECT_COLOR }}
                />
                <span className="start-session-name">
                  {runningSubject?.name ?? UNKNOWN_SUBJECT_LABEL}
                </span>
                <span className="start-session-clock">
                  {formatClock(effectiveMs(active, now()))}
                </span>
                {state === 'paused' ? <span className="start-session-paused">pauza</span> : null}
              </span>
              <a
                className="btn btn-secondary start-session-link"
                href={routeHref({ view: 'subject', subjectId: active.subjectId })}
              >
                Wróć do sesji
              </a>
            </div>
          ) : activeSubjects.length > 0 ? (
            <button
              className="btn btn-primary start-session-btn"
              type="button"
              aria-haspopup="dialog"
              onClick={() => {
                void openDialog();
              }}
            >
              Start sesji
            </button>
          ) : !subjectsLoadError ? (
            <div className="start-session-empty">
              <p className="start-session-empty-text">{EMPTY_SUBJECTS_MESSAGE}</p>
              <button className="btn btn-primary" type="button" onClick={onAddSubject}>
                Dodaj przedmiot
              </button>
            </div>
          ) : null}

          {subjects.length > 0 ? (
            <div className="start-topic-row">
              {activeSubjects.length > 0 ? (
                <button
                  className="btn btn-secondary start-topic-btn"
                  type="button"
                  aria-haspopup="dialog"
                  onClick={() => {
                    void openTopicDialog();
                  }}
                >
                  Dodaj notatkę
                </button>
              ) : null}
              <button
                className="btn btn-secondary start-topic-btn"
                type="button"
                aria-haspopup="dialog"
                onClick={openNotesDialog}
              >
                Notatki
              </button>
            </div>
          ) : null}

          {topicStatus ? (
            <p className="start-session-status" role="status">
              {topicStatus}
            </p>
          ) : null}
        </div>
      ) : null}

      <Dialog
        open={open}
        title="Start sesji"
        labelledBy="start-session-heading"
        initialFocus="input:checked"
        onClose={closeDialog}
      >
        <div className="start-session-panel">
          {startError ? (
            <p className="app-alert" role="alert">
              {START_ERROR_MESSAGE}
            </p>
          ) : null}

          {optionsMounted ? (
            <fieldset className="start-session-fieldset">
              <legend className="start-session-legend">Przedmiot</legend>
              <div className="start-session-options">
                {activeSubjects.map((subject) => (
                  <label className="start-session-option" key={subject.id}>
                    <input
                      type="radio"
                      name="start-session-subject"
                      value={subject.id}
                      checked={selectedId === subject.id}
                      onChange={() => {
                        setSelectedId(subject.id);
                      }}
                    />
                    <span
                      className="subject-color-dot"
                      aria-hidden="true"
                      style={{ backgroundColor: subject.color }}
                    />
                    <span className="start-session-option-name">{subject.name}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ) : null}

          <div className="start-session-actions">
            <button
              className="btn btn-primary"
              type="button"
              disabled={busy || !selectedSubject}
              onClick={() => {
                void handleStart();
              }}
            >
              Start
            </button>
            <button
              className="btn btn-secondary"
              type="button"
              disabled={busy || !selectedSubject}
              onClick={handleOpenSubject}
            >
              Otwórz przedmiot
            </button>
            <button className="btn btn-ghost" type="button" disabled={busy} onClick={closeDialog}>
              Anuluj
            </button>
          </div>
        </div>
      </Dialog>

      <QuickTopicDialog
        open={topicOpen}
        subjects={activeSubjects}
        defaultSubjectId={topicDefaultId}
        onClose={closeTopicDialog}
        onSaved={handleTopicSaved}
      />

      <NotesDialog open={notesOpen} subjects={subjects} onClose={closeNotesDialog} />
    </section>
  );
}
