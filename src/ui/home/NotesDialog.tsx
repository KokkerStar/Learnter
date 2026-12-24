import type React from 'react';
import { useEffect, useId, useState } from 'react';
import type { Subject, TopicCounts } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { Dialog } from '../common/Dialog.tsx';
import { routeHref } from '../navigation.ts';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać liczby notatek.';

function countsLabel(counts: TopicCounts | undefined): string {
  return counts ? `Do powtórki: ${counts.open} · Opanowane: ${counts.done}` : 'Brak notatek';
}

type NotesDialogProps = {
  open: boolean;
  subjects: Subject[];
  onClose: () => void;
};

export function NotesDialog({ open, subjects, onClose }: NotesDialogProps): React.JSX.Element {
  const { topics } = useAppServices();
  const headingId = useId();
  const [counts, setCounts] = useState<Record<string, TopicCounts> | null>(null);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    if (!open) {
      return;
    }
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void topics
        .countBySubject()
        .then((next) => {
          if (!cancelled && seq === requestSeq) {
            setCounts(next);
            setLoadError(false);
          }
        })
        .catch(() => {
          if (!cancelled && seq === requestSeq) {
            setLoadError(true);
          }
        });
    }

    load();
    const unsubscribe = topics.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [open, topics]);

  const activeSubjects = subjects.filter((item) => item.archivedAt === undefined);
  // Without counts we cannot tell which archived subjects have notes, so list them all.
  const archivedSubjects = subjects.filter(
    (item) => item.archivedAt !== undefined && (loadError || counts?.[item.id] !== undefined),
  );

  return (
    <Dialog open={open} labelledBy={headingId} onClose={onClose}>
      <div className="start-session-panel">
        <h2 id={headingId} className="section-heading">
          Notatki przedmiotów
        </h2>

        {loadError ? (
          <p className="app-alert" role="alert">
            {LOAD_ERROR_MESSAGE}
          </p>
        ) : null}

        {open && (counts !== null || loadError) ? (
          activeSubjects.length + archivedSubjects.length === 0 ? (
            <p className="topics-empty">Brak notatek.</p>
          ) : (
            <ul className="notes-picker-list">
              {[...activeSubjects, ...archivedSubjects].map((subject) => (
                <li key={subject.id}>
                  <a
                    className="notes-picker-link"
                    href={routeHref({ view: 'notes', subjectId: subject.id })}
                    onClick={onClose}
                  >
                    <span
                      className="subject-color-dot"
                      aria-hidden="true"
                      style={{ backgroundColor: subject.color }}
                    />
                    <span className="notes-picker-text">
                      <span className="start-session-option-name">
                        {subject.name}
                        {subject.archivedAt !== undefined ? ' (archiwum)' : ''}
                      </span>
                      {!loadError ? (
                        <span className="notes-picker-counts">
                          {countsLabel(counts?.[subject.id])}
                        </span>
                      ) : null}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          )
        ) : null}
      </div>
    </Dialog>
  );
}
