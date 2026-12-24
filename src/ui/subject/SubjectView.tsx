import type React from 'react';
import { useEffect, useRef, useState } from 'react';
import type { SummaryOverview, WeekTotals } from '../../app/index.ts';
import type { Subject } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { formatDuration } from '../format.ts';
import { routeHref } from '../navigation.ts';
import { useSubjectList } from '../subjects/useSubjectList.ts';
import { TimerPanel } from '../timer/TimerPanel.tsx';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';

type SubjectStatsData = {
  overview: SummaryOverview;
  week: WeekTotals;
};

type SubjectViewProps = {
  subjectId: string;
};

export function SubjectView({ subjectId }: SubjectViewProps): React.JSX.Element | null {
  const { summary, goals, sessions } = useAppServices();
  const { subjects, error: subjectsLoadError } = useSubjectList();

  const [stats, setStats] = useState<SubjectStatsData | null>(null);
  const [loadError, setLoadError] = useState(false);

  const headingRef = useRef<HTMLHeadingElement>(null);
  const focusedSubjectIdRef = useRef<string | null>(null);

  let subject: Subject | undefined;
  for (const item of subjects) {
    if (item.id === subjectId) {
      subject = item;
      break;
    }
  }

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void Promise.all([summary.getOverview(), goals.getWeek()])
        .then(([overview, week]) => {
          if (!cancelled && seq === requestSeq) {
            setStats({ overview, week });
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
    const unsubscribe = sessions.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [summary, goals, sessions]);

  useEffect(() => {
    if (!subject || focusedSubjectIdRef.current === subjectId) {
      return;
    }
    focusedSubjectIdRef.current = subjectId;
    window.scrollTo(0, 0);
    headingRef.current?.focus();
  }, [subjectId, subject]);

  if (!subject) {
    return null;
  }

  const hasLoadError = subjectsLoadError || loadError;
  const todayMs = stats?.overview.today.bySubjectMs[subjectId] ?? 0;
  const week7dMs = stats?.overview['7d'].bySubjectMs[subjectId] ?? 0;
  const allMs = stats?.overview.all.bySubjectMs[subjectId] ?? 0;
  const calendarWeekMs = stats?.week.bySubjectMs[subjectId] ?? 0;
  const weekValue =
    subject.weeklyGoalMinutes !== undefined
      ? `${formatDuration(calendarWeekMs)} / cel ${formatDuration(subject.weeklyGoalMinutes * 60_000)}`
      : formatDuration(calendarWeekMs);

  return (
    <div className="subject-view">
      <div className="subject-view-header">
        <a className="btn btn-ghost subject-back-link" href={routeHref({ view: 'home' })}>
          ‹ Przedmioty
        </a>
        <h2 ref={headingRef} id="subject-view-heading" className="subject-view-title" tabIndex={-1}>
          <span
            className="subject-color-dot"
            aria-hidden="true"
            style={{ backgroundColor: subject.color }}
          />
          <span className="subject-view-name">{subject.name}</span>
        </h2>
        <a
          className="btn btn-secondary subject-notes-link"
          href={routeHref({ view: 'notes', subjectId })}
        >
          Notatki
        </a>
      </div>

      {hasLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {stats ? (
        <dl className="subject-stats">
          <div className="subject-stat">
            <dt className="subject-stat-label">Dziś</dt>
            <dd className="subject-stat-value">{formatDuration(todayMs)}</dd>
          </div>
          <div className="subject-stat">
            <dt className="subject-stat-label">7 dni</dt>
            <dd className="subject-stat-value">{formatDuration(week7dMs)}</dd>
          </div>
          <div className="subject-stat">
            <dt className="subject-stat-label">Łącznie</dt>
            <dd className="subject-stat-value">{formatDuration(allMs)}</dd>
          </div>
          <div className="subject-stat">
            <dt className="subject-stat-label">Ten tydzień</dt>
            <dd className="subject-stat-value">{weekValue}</dd>
          </div>
        </dl>
      ) : null}

      <TimerPanel subjectId={subjectId} />
    </div>
  );
}
