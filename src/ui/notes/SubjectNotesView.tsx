import type React from 'react';
import { useEffect, useRef } from 'react';
import type { Subject } from '../../domain/index.ts';
import { routeHref } from '../navigation.ts';
import { DoneTopics } from '../topics/DoneTopics.tsx';
import { OpenTopics } from '../topics/OpenTopics.tsx';

const ARCHIVED_MESSAGE =
  'Przedmiot jest w archiwum. Możesz przeglądać i odznaczać notatki, a nowe dodasz po przywróceniu przedmiotu w „Ustawieniach”.';

type SubjectNotesViewProps = {
  subject: Subject;
};

export function SubjectNotesView({ subject }: SubjectNotesViewProps): React.JSX.Element {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const isArchived = subject.archivedAt !== undefined;

  useEffect(() => {
    window.scrollTo(0, 0);
    headingRef.current?.focus();
  }, []);

  return (
    <div className="subject-view">
      <div className="subject-view-header">
        <a className="btn btn-ghost subject-back-link" href={routeHref({ view: 'home' })}>
          ‹ Ekran główny
        </a>
        <h2 ref={headingRef} className="subject-view-title" tabIndex={-1}>
          <span
            className="subject-color-dot"
            aria-hidden="true"
            style={{ backgroundColor: subject.color }}
          />
          <span className="subject-view-name">Notatki: {subject.name}</span>
        </h2>
        {!isArchived ? (
          <a
            className="btn btn-secondary subject-notes-link"
            href={routeHref({ view: 'subject', subjectId: subject.id })}
          >
            Otwórz przedmiot
          </a>
        ) : null}
      </div>

      {isArchived ? <p className="notes-archived-info">{ARCHIVED_MESSAGE}</p> : null}

      <div className="notes-card">
        <OpenTopics subjectId={subject.id} canAdd={!isArchived} />
        <DoneTopics subjectId={subject.id} />
      </div>
    </div>
  );
}
