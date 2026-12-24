import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { TOPIC_TEXT_MAX, type OpenTopic, type ReviewTopic } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { formatDateKey } from '../format.ts';

const EMPTY_TOPICS_MESSAGE = 'Brak zagadnień do powtórki.';
const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać zagadnień.';
const SAVE_ERROR_MESSAGE = 'Nie udało się zapisać zmian.';
const TEXT_EMPTY_MESSAGE = 'Wpisz zagadnienie.';
const TEXT_TOO_LONG_MESSAGE = 'Zagadnienie może mieć najwyżej 200 znaków.';

type SubjectOpenTopic = Extract<OpenTopic, { kind: 'subject' }>;

type UndoState =
  | { subjectId: string; action: 'done'; topic: OpenTopic }
  | { subjectId: string; action: 'removed'; topic: ReviewTopic };

type EditingState = {
  subjectId: string;
  topicId: string;
  draft: string;
  error: string | null;
};

type PendingAction = {
  key: string;
  kind: 'done' | 'remove';
};

function topicKey(topic: OpenTopic): string {
  return topic.kind === 'session' ? `session-${topic.sessionId}` : `subject-${topic.topicId}`;
}

// A mastered item can also be reopened outside this list, which makes its "Cofnij" stale.
function isReopened(undo: UndoState, items: OpenTopic[]): boolean {
  if (undo.action !== 'done') {
    return false;
  }
  const key = topicKey(undo.topic);
  return items.some((item) => topicKey(item) === key);
}

type OpenTopicsProps = {
  subjectId: string;
  canAdd?: boolean;
};

export function OpenTopics({ subjectId, canAdd = true }: OpenTopicsProps) {
  const { topics } = useAppServices();
  const headingId = useId();
  const inputId = useId();
  const formErrorId = useId();
  const editInputId = useId();
  const editErrorId = useId();
  const editInputRef = useRef<HTMLInputElement | null>(null);

  const [items, setItems] = useState<OpenTopic[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);

  const [draft, setDraft] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const [undoState, setUndoState] = useState<UndoState | null>(null);
  const [undoing, setUndoing] = useState(false);

  const [editing, setEditing] = useState<EditingState | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const visibleUndo = undoState && undoState.subjectId === subjectId ? undoState : null;
  const visibleEditing = editing && editing.subjectId === subjectId ? editing : null;
  const editingTopicId = visibleEditing?.topicId ?? null;

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void topics
        .listOpen(subjectId)
        .then((nextItems) => {
          if (!cancelled && seq === requestSeq) {
            setItems(nextItems);
            setLoadError(false);
            setUndoState((prev) =>
              prev && (prev.subjectId !== subjectId || isReopened(prev, nextItems)) ? null : prev,
            );
            setEditing((prev) => (prev && prev.subjectId !== subjectId ? null : prev));
          }
        })
        .catch(() => {
          if (!cancelled && seq === requestSeq) {
            setLoadError(true);
            setUndoState((prev) => (prev && prev.subjectId !== subjectId ? null : prev));
            setEditing((prev) => (prev && prev.subjectId !== subjectId ? null : prev));
          }
        });
    }

    load();
    const unsubscribe = topics.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [subjectId, topics]);

  useEffect(() => {
    if (editingTopicId !== null) {
      editInputRef.current?.focus();
    }
  }, [editingTopicId]);

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (adding) {
      return;
    }
    setAdding(true);
    setFormError(null);
    setSaveError(false);
    try {
      const result = await topics.add(subjectId, draft);
      if (result.ok) {
        setDraft('');
        setFormError(null);
        setUndoState(null);
      } else if (result.error === 'textEmpty') {
        setFormError(TEXT_EMPTY_MESSAGE);
      } else if (result.error === 'textTooLong') {
        setFormError(TEXT_TOO_LONG_MESSAGE);
      } else {
        setFormError(SAVE_ERROR_MESSAGE);
      }
    } catch {
      setFormError(SAVE_ERROR_MESSAGE);
    } finally {
      setAdding(false);
    }
  }

  async function handleMarkDone(topic: OpenTopic) {
    if (savingEdit || pendingAction !== null || undoing) {
      return;
    }
    const key = topicKey(topic);
    setPendingAction({ key, kind: 'done' });
    setSaveError(false);
    setUndoState(null);
    try {
      if (topic.kind === 'session') {
        await topics.setDone(topic.sessionId, true);
      } else {
        await topics.setTopicDone(topic.topicId, true);
      }
      setUndoState({ subjectId, action: 'done', topic });
    } catch {
      setSaveError(true);
    } finally {
      setPendingAction((current) => (current?.key === key ? null : current));
    }
  }

  async function handleRemove(topic: SubjectOpenTopic) {
    if (savingEdit || pendingAction !== null || undoing) {
      return;
    }
    const key = topicKey(topic);
    setPendingAction({ key, kind: 'remove' });
    setSaveError(false);
    setUndoState(null);
    try {
      const removed = await topics.remove(topic.topicId);
      setUndoState({ subjectId, action: 'removed', topic: removed });
    } catch {
      setSaveError(true);
    } finally {
      setPendingAction((current) => (current?.key === key ? null : current));
    }
  }

  async function handleUndo(undo: UndoState) {
    if (undoing || pendingAction !== null) {
      return;
    }
    setUndoing(true);
    setSaveError(false);
    try {
      if (undo.action === 'done') {
        if (undo.topic.kind === 'session') {
          await topics.setDone(undo.topic.sessionId, false);
        } else {
          await topics.setTopicDone(undo.topic.topicId, false);
        }
      } else {
        await topics.restore(undo.topic);
      }
      setUndoState(null);
    } catch {
      setSaveError(true);
    } finally {
      setUndoing(false);
    }
  }

  function handleStartEdit(topic: SubjectOpenTopic) {
    if (savingEdit || pendingAction !== null || undoing) {
      return;
    }
    setSaveError(false);
    setEditing({
      subjectId,
      topicId: topic.topicId,
      draft: topic.note,
      error: null,
    });
  }

  async function handleEditSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!visibleEditing || savingEdit) {
      return;
    }
    const targetTopicId = visibleEditing.topicId;
    const targetDraft = visibleEditing.draft;
    setSavingEdit(true);
    setSaveError(false);
    setEditing((prev) =>
      prev && prev.topicId === targetTopicId ? { ...prev, error: null } : prev,
    );
    try {
      const result = await topics.updateText(targetTopicId, targetDraft);
      if (result.ok) {
        setEditing((prev) => (prev && prev.topicId === targetTopicId ? null : prev));
      } else {
        const message = result.error === 'textEmpty' ? TEXT_EMPTY_MESSAGE : TEXT_TOO_LONG_MESSAGE;
        setEditing((prev) =>
          prev && prev.topicId === targetTopicId ? { ...prev, error: message } : prev,
        );
      }
    } catch {
      setEditing((prev) =>
        prev && prev.topicId === targetTopicId ? { ...prev, error: SAVE_ERROR_MESSAGE } : prev,
      );
    } finally {
      setSavingEdit(false);
    }
  }

  const isActionBusy = pendingAction !== null || undoing;

  return (
    <section className="topics-section" aria-labelledby={headingId}>
      <h3 className="topics-heading" id={headingId}>
        Do powtórki
      </h3>

      {canAdd ? (
        <form
          className="topics-form"
          aria-label="Nowe zagadnienie"
          onSubmit={(event) => void handleAdd(event)}
          noValidate
        >
          <div className="topics-form-row">
            <label className="visually-hidden" htmlFor={inputId}>
              Nowe zagadnienie
            </label>
            <input
              className="form-input topics-input"
              id={inputId}
              type="text"
              maxLength={TOPIC_TEXT_MAX}
              placeholder="Nowe zagadnienie"
              value={draft}
              disabled={adding}
              onChange={(event) => {
                setDraft(event.target.value);
                if (formError !== null) {
                  setFormError(null);
                }
              }}
              aria-invalid={Boolean(formError)}
              aria-describedby={formError ? formErrorId : undefined}
            />
            <button className="btn btn-secondary topics-add-btn" type="submit" disabled={adding}>
              Dodaj
            </button>
          </div>
          {formError ? (
            <p className="field-error" id={formErrorId} role="alert">
              {formError}
            </p>
          ) : null}
        </form>
      ) : null}

      {loadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {saveError ? (
        <p className="app-alert" role="alert">
          {SAVE_ERROR_MESSAGE}
        </p>
      ) : null}

      {visibleUndo ? (
        <div className="topics-undo">
          <span className="topics-undo-text" role="status">
            {visibleUndo.action === 'done'
              ? `Opanowane: ${visibleUndo.topic.note}`
              : `Usunięto: ${visibleUndo.topic.text}`}
          </span>
          <button
            className="btn btn-ghost topics-undo-btn"
            type="button"
            disabled={isActionBusy}
            onClick={() => void handleUndo(visibleUndo)}
          >
            Cofnij
          </button>
        </div>
      ) : null}

      {items !== null && !loadError ? (
        items.length === 0 ? (
          <p className="topics-empty">{EMPTY_TOPICS_MESSAGE}</p>
        ) : (
          <ul className="topics-list" aria-label="Zagadnienia do powtórki">
            {items.map((topic) => {
              const key = topicKey(topic);
              const isMarkingDone = pendingAction?.key === key && pendingAction.kind === 'done';
              const isEditing =
                topic.kind === 'subject' && visibleEditing?.topicId === topic.topicId;

              return (
                <li className="topics-item" key={key}>
                  {isEditing && visibleEditing ? (
                    <form
                      className="topics-edit-form"
                      aria-label="Edycja zagadnienia"
                      onSubmit={(event) => void handleEditSubmit(event)}
                      onKeyDown={(event) => {
                        if (event.key === 'Escape' && !savingEdit) {
                          event.preventDefault();
                          setEditing(null);
                        }
                      }}
                      noValidate
                    >
                      <div className="topics-edit-row">
                        <label className="visually-hidden" htmlFor={editInputId}>
                          Treść zagadnienia
                        </label>
                        <input
                          ref={editInputRef}
                          className="form-input topics-input"
                          id={editInputId}
                          type="text"
                          maxLength={TOPIC_TEXT_MAX}
                          value={visibleEditing.draft}
                          disabled={savingEdit}
                          onChange={(event) => {
                            const nextValue = event.target.value;
                            setEditing((prev) =>
                              prev ? { ...prev, draft: nextValue, error: null } : prev,
                            );
                          }}
                          aria-invalid={Boolean(visibleEditing.error)}
                          aria-describedby={visibleEditing.error ? editErrorId : undefined}
                        />
                        <div className="topics-edit-actions">
                          <button
                            className="btn btn-secondary topics-edit-btn"
                            type="submit"
                            disabled={savingEdit}
                          >
                            Zapisz
                          </button>
                          <button
                            className="btn btn-ghost topics-edit-btn"
                            type="button"
                            disabled={savingEdit}
                            onClick={() => setEditing(null)}
                          >
                            Anuluj
                          </button>
                        </div>
                      </div>
                      {visibleEditing.error ? (
                        <p className="field-error" id={editErrorId} role="alert">
                          {visibleEditing.error}
                        </p>
                      ) : null}
                    </form>
                  ) : (
                    <div className="topics-row">
                      <label className="topics-label">
                        <input
                          className="topics-checkbox"
                          type="checkbox"
                          checked={isMarkingDone}
                          disabled={isActionBusy || savingEdit}
                          onChange={() => void handleMarkDone(topic)}
                        />
                        <span className="topics-note">{topic.note}</span>
                      </label>
                      <div className="topics-meta">
                        <span className="topics-date">{formatDateKey(topic.date)}</span>
                        {topic.kind === 'subject' ? (
                          <div className="topics-actions">
                            <button
                              className="btn btn-ghost topics-action-btn"
                              type="button"
                              aria-label={`Edytuj: ${topic.note}`}
                              disabled={isActionBusy || savingEdit}
                              onClick={() => handleStartEdit(topic)}
                            >
                              Edytuj
                            </button>
                            <button
                              className="btn btn-ghost topics-action-btn"
                              type="button"
                              aria-label={`Usuń: ${topic.note}`}
                              disabled={isActionBusy || savingEdit}
                              onClick={() => void handleRemove(topic)}
                            >
                              Usuń
                            </button>
                          </div>
                        ) : null}
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )
      ) : null}
    </section>
  );
}
