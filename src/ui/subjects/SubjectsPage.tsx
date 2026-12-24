import { useEffect, useRef, useState } from 'react';
import type { Subject, SubjectErrors, SubjectInput } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { routeHref } from '../navigation.ts';
import { SubjectForm } from './SubjectForm.tsx';
import { useSubjectList } from './useSubjectList.ts';

const NAME_TAKEN_MESSAGE = 'Masz już aktywny przedmiot o tej nazwie.';
const SAVE_ERROR_MESSAGE = 'Nie udało się zapisać zmian. Spróbuj ponownie.';
const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';

type SubjectsPageProps = {
  onNavigate?: () => void;
};

export function SubjectsPage({ onNavigate }: SubjectsPageProps) {
  const { subjects: subjectService } = useAppServices();
  const { subjects, loaded, error: loadError } = useSubjectList();

  const [editingId, setEditingId] = useState<string | null>(null);
  const [showArchive, setShowArchive] = useState(false);
  const [restoreErrors, setRestoreErrors] = useState<Record<string, string>>({});
  const [saveError, setSaveError] = useState<string | null>(null);

  const pendingFocusIdRef = useRef<string | null>(null);
  const editButtonRefs = useRef<Map<string, HTMLButtonElement>>(new Map());

  useEffect(() => {
    if (editingId === null && pendingFocusIdRef.current !== null) {
      const targetId = pendingFocusIdRef.current;
      pendingFocusIdRef.current = null;
      editButtonRefs.current.get(targetId)?.focus();
    }
  }, [editingId, subjects]);

  const activeSubjects: Subject[] = [];
  const archivedSubjects: Subject[] = [];
  for (const item of subjects) {
    if (item.archivedAt === undefined) {
      activeSubjects.push(item);
    } else {
      archivedSubjects.push(item);
    }
  }

  async function handleCreate(input: SubjectInput): Promise<SubjectErrors> {
    try {
      const result = await subjectService.create(input);
      if (!result.ok) {
        return result.errors;
      }
      setSaveError(null);
      setRestoreErrors({});
      return {};
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
      return {};
    }
  }

  async function handleUpdate(id: string, input: SubjectInput): Promise<SubjectErrors> {
    try {
      const result = await subjectService.update(id, input);
      if (!result.ok) {
        return result.errors;
      }
      setSaveError(null);
      pendingFocusIdRef.current = id;
      setEditingId(null);
      setRestoreErrors({});
      return {};
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
      return {};
    }
  }

  function handleCancelEdit(id: string) {
    pendingFocusIdRef.current = id;
    setEditingId(null);
  }

  async function handleArchive(id: string) {
    try {
      await subjectService.archive(id);
      setSaveError(null);
      if (editingId === id) {
        setEditingId(null);
      }
      setRestoreErrors({});
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
    }
  }

  async function handleRestore(id: string) {
    try {
      const result = await subjectService.restore(id);
      if (!result.ok) {
        setRestoreErrors((prev) => ({ ...prev, [id]: NAME_TAKEN_MESSAGE }));
        return;
      }
      setSaveError(null);
      setRestoreErrors((prev) => {
        const next = { ...prev };
        delete next[id];
        return next;
      });
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
    }
  }

  return (
    <section className="subjects-section" aria-labelledby="subjects-heading">
      <h2 className="section-heading" id="subjects-heading">
        Przedmioty
      </h2>

      <SubjectForm
        ariaLabel="Dodaj przedmiot"
        submitLabel="Dodaj"
        resetOnSuccess
        onSubmit={handleCreate}
      />

      {loadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {saveError ? (
        <p className="app-alert" role="alert">
          {saveError}
        </p>
      ) : null}

      {loaded && !loadError && activeSubjects.length === 0 ? (
        <p className="empty-state">Nie masz jeszcze przedmiotów. Dodaj pierwszy powyżej.</p>
      ) : null}

      {activeSubjects.length > 0 ? (
        <ul className="subject-list">
          {activeSubjects.map((subject) => (
            <li className="subject-item" key={subject.id}>
              {editingId === subject.id ? (
                <SubjectForm
                  ariaLabel={`Edytuj przedmiot: ${subject.name}`}
                  initialValues={{
                    name: subject.name,
                    color: subject.color,
                    weeklyGoalMinutes: subject.weeklyGoalMinutes,
                  }}
                  submitLabel="Zapisz"
                  autoFocusName
                  inline
                  onSubmit={(input) => handleUpdate(subject.id, input)}
                  onCancel={() => handleCancelEdit(subject.id)}
                />
              ) : (
                <div className="subject-row">
                  <div className="subject-identity">
                    <span
                      className="subject-color-dot"
                      aria-hidden="true"
                      style={{ backgroundColor: subject.color }}
                    />
                    <div className="subject-meta">
                      <span className="subject-name">{subject.name}</span>
                      {subject.weeklyGoalMinutes !== undefined ? (
                        <span className="subject-goal">
                          cel: {subject.weeklyGoalMinutes} min/tydz.
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <div className="subject-actions">
                    <a
                      className="btn btn-secondary subject-notes-link"
                      href={routeHref({ view: 'notes', subjectId: subject.id })}
                      aria-label={`Notatki: ${subject.name}`}
                      onClick={onNavigate}
                    >
                      Notatki
                    </a>
                    <button
                      ref={(node) => {
                        if (node) {
                          editButtonRefs.current.set(subject.id, node);
                        } else {
                          editButtonRefs.current.delete(subject.id);
                        }
                      }}
                      className="btn btn-secondary"
                      type="button"
                      aria-label={`Edytuj: ${subject.name}`}
                      onClick={() => setEditingId(subject.id)}
                    >
                      Edytuj
                    </button>
                    <button
                      className="btn btn-ghost"
                      type="button"
                      aria-label={`Archiwizuj: ${subject.name}`}
                      onClick={() => void handleArchive(subject.id)}
                    >
                      Archiwizuj
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      ) : null}

      {archivedSubjects.length > 0 ? (
        <div className="archive-section">
          <button
            className="btn btn-ghost"
            type="button"
            aria-expanded={showArchive}
            onClick={() => setShowArchive((prev) => !prev)}
          >
            {showArchive ? 'Ukryj archiwum' : `Pokaż archiwum (${archivedSubjects.length})`}
          </button>

          {showArchive ? (
            <ul className="subject-list">
              {archivedSubjects.map((subject) => {
                const restoreError = restoreErrors[subject.id];
                return (
                  <li className="subject-item subject-item-archived" key={subject.id}>
                    <div className="subject-row">
                      <div className="subject-identity">
                        <span
                          className="subject-color-dot"
                          aria-hidden="true"
                          style={{ backgroundColor: subject.color }}
                        />
                        <div className="subject-meta">
                          <span className="subject-name">{subject.name}</span>
                          {subject.weeklyGoalMinutes !== undefined ? (
                            <span className="subject-goal">
                              cel: {subject.weeklyGoalMinutes} min/tydz.
                            </span>
                          ) : null}
                        </div>
                      </div>
                      <div className="subject-actions">
                        <a
                          className="btn btn-secondary subject-notes-link"
                          href={routeHref({ view: 'notes', subjectId: subject.id })}
                          aria-label={`Notatki: ${subject.name}`}
                          onClick={onNavigate}
                        >
                          Notatki
                        </a>
                        <button
                          className="btn btn-secondary"
                          type="button"
                          aria-label={`Przywróć: ${subject.name}`}
                          onClick={() => void handleRestore(subject.id)}
                        >
                          Przywróć
                        </button>
                      </div>
                    </div>
                    {restoreError ? (
                      <p className="restore-error" role="alert">
                        {restoreError}
                      </p>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
