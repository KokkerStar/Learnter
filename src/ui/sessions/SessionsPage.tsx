import { useEffect, useState } from 'react';
import {
  effectiveMs,
  isLongSession,
  type SessionErrors,
  type SessionInput,
  type StudySession,
  type Subject,
} from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { formatClock, formatDateTime } from '../format.ts';
import { useSubjectList } from '../subjects/useSubjectList.ts';
import { SessionForm } from './SessionForm.tsx';

const RECENT_LIMIT = 20;
const SAVE_ERROR_MESSAGE = 'Nie udało się zapisać zmian. Spróbuj ponownie.';
const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';

export function SessionsPage() {
  const { sessions: sessionService, topics, now } = useAppServices();
  const { subjects, error: subjectsLoadError } = useSubjectList();

  const [recentSessions, setRecentSessions] = useState<StudySession[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [togglingTopicId, setTogglingTopicId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void sessionService
        .listRecent(RECENT_LIMIT)
        .then((list) => {
          if (!cancelled && seq === requestSeq) {
            setRecentSessions(list);
            setLoadError(false);
            setLoaded(true);
          }
        })
        .catch(() => {
          if (!cancelled && seq === requestSeq) {
            setLoadError(true);
            setLoaded(true);
          }
        });
    }

    load();
    const unsubscribe = sessionService.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [sessionService]);

  const activeSubjects: Subject[] = [];
  const subjectById = new Map<string, Subject>();
  for (const item of subjects) {
    subjectById.set(item.id, item);
    if (item.archivedAt === undefined) {
      activeSubjects.push(item);
    }
  }

  function getEditableSubjects(sessionSubjectId: string): Subject[] {
    if (activeSubjects.some((item) => item.id === sessionSubjectId)) {
      return activeSubjects;
    }
    const archivedOwner = subjectById.get(sessionSubjectId);
    return archivedOwner ? [archivedOwner, ...activeSubjects] : activeSubjects;
  }

  async function handleUpdate(
    id: string,
    input: SessionInput,
    confirmLong: boolean,
  ): Promise<SessionErrors> {
    try {
      const result = await sessionService.update(id, input, { confirmLong });
      if (!result.ok) {
        return result.errors;
      }
      setSaveError(null);
      setEditingId(null);
      return {};
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
      return {};
    }
  }

  async function handleRemove(id: string) {
    if (removingId !== null) {
      return;
    }
    setRemovingId(id);
    try {
      await sessionService.remove(id);
      setSaveError(null);
      setConfirmDeleteId(null);
      if (editingId === id) {
        setEditingId(null);
      }
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
    } finally {
      setRemovingId(null);
    }
  }

  async function handleToggleTopic(id: string, done: boolean) {
    if (togglingTopicId !== null) {
      return;
    }
    setTogglingTopicId(id);
    try {
      await topics.setDone(id, done);
      setSaveError(null);
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
    } finally {
      setTogglingTopicId((current) => (current === id ? null : current));
    }
  }

  const hasLoadError = loadError || subjectsLoadError;
  const currentNow = now();

  return (
    <section className="sessions-section" aria-labelledby="sessions-heading">
      {hasLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {saveError ? (
        <p className="app-alert" role="alert">
          {saveError}
        </p>
      ) : null}

      {loaded && !hasLoadError && recentSessions.length === 0 ? (
        <p className="empty-state">Brak zakończonych sesji.</p>
      ) : null}

      {recentSessions.length > 0 ? (
        <ul className="session-list">
          {recentSessions.map((item) => {
            const subject = subjectById.get(item.subjectId);
            const startLabel = formatDateTime(item.startedAt);
            const endTime = item.endedAt ?? currentNow;
            const endHm = formatDateTime(endTime).slice(-5);
            const durationLabel = formatClock(effectiveMs(item, endTime));
            const isDeleting = confirmDeleteId === item.id;

            return (
              <li className="session-item" key={item.id}>
                {editingId === item.id ? (
                  <SessionForm
                    ariaLabel={`Edytuj sesję z ${startLabel}`}
                    initialValues={{
                      subjectId: item.subjectId,
                      startedAt: item.startedAt,
                      endedAt: endTime,
                      note: item.note,
                    }}
                    subjects={getEditableSubjects(item.subjectId)}
                    initialLong={isLongSession(item, endTime)}
                    inline
                    onSubmit={(input, confirmLong) => handleUpdate(item.id, input, confirmLong)}
                    onCancel={() => setEditingId(null)}
                  />
                ) : (
                  <div className="session-card-body">
                    <div className="session-row">
                      <div className="subject-identity">
                        {subject ? (
                          <span
                            className="subject-color-dot"
                            aria-hidden="true"
                            style={{ backgroundColor: subject.color }}
                          />
                        ) : null}
                        <div className="session-meta">
                          <div className="session-title-row">
                            <span className="subject-name">{subject?.name ?? ''}</span>
                            {item.source === 'manual' ? (
                              <span className="session-badge">ręczna</span>
                            ) : null}
                          </div>
                          <span className="session-range">
                            {startLabel}–{endHm}
                          </span>
                        </div>
                      </div>

                      <div className="session-right">
                        <span className="session-duration">{durationLabel}</span>
                        {!isDeleting ? (
                          <div className="subject-actions">
                            <button
                              className="btn btn-secondary"
                              type="button"
                              aria-label={`Edytuj sesję z ${startLabel}`}
                              onClick={() => {
                                setEditingId(item.id);
                                setConfirmDeleteId(null);
                                setSaveError(null);
                              }}
                            >
                              Edytuj
                            </button>
                            <button
                              className="btn btn-ghost"
                              type="button"
                              aria-label={`Usuń sesję z ${startLabel}`}
                              onClick={() => {
                                setConfirmDeleteId(item.id);
                                setSaveError(null);
                              }}
                            >
                              Usuń
                            </button>
                          </div>
                        ) : null}
                      </div>
                    </div>

                    {item.note ? (
                      <div className="topics-history-note">
                        <p className="session-note">{item.note}</p>
                        <label className="topics-history-toggle">
                          <input
                            className="topics-checkbox"
                            type="checkbox"
                            aria-label={`Opanowane: ${item.note}`}
                            checked={item.noteDoneAt !== undefined}
                            disabled={togglingTopicId === item.id}
                            onChange={(event) =>
                              void handleToggleTopic(item.id, event.target.checked)
                            }
                          />
                          <span>Opanowane</span>
                        </label>
                      </div>
                    ) : null}

                    {isDeleting ? (
                      <div
                        className="delete-confirm"
                        role="group"
                        aria-label="Potwierdzenie usunięcia"
                      >
                        <span className="delete-confirm-text">Usunąć tę sesję?</span>
                        <div className="form-actions">
                          <button
                            className="btn btn-danger"
                            type="button"
                            disabled={removingId === item.id}
                            onClick={() => void handleRemove(item.id)}
                          >
                            Usuń
                          </button>
                          <button
                            className="btn btn-secondary"
                            type="button"
                            disabled={removingId === item.id}
                            onClick={() => setConfirmDeleteId(null)}
                          >
                            Anuluj
                          </button>
                        </div>
                      </div>
                    ) : null}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      ) : null}
    </section>
  );
}
