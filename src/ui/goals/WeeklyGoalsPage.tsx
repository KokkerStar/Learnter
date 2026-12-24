import type React from 'react';
import { useEffect, useState } from 'react';
import type { WeekTotals } from '../../app/index.ts';
import {
  GOAL_HISTORY_WEEKS,
  goalChart,
  goalHistory,
  goalProgress,
  type DateKey,
  type GoalProgress,
  type GoalWeek,
  type PastWeek,
  type Subject,
} from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { Dialog } from '../common/Dialog.tsx';
import { formatDateKey, formatDuration } from '../format.ts';
import { routeHref } from '../navigation.ts';
import { useSubjectList } from '../subjects/useSubjectList.ts';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';
const EMPTY_GOALS_MESSAGE = 'Ustaw cel tygodniowy przy przedmiocie, aby śledzić postęp.';
const EMPTY_HISTORY_MESSAGE = 'Brak zakończonych tygodni.';
const HISTORY_NOTE_MESSAGE = 'Historia według obecnego celu.';
const CHART_CAPTION = 'Postęp celów w tym tygodniu';

type GoalsData = {
  week: WeekTotals;
  pastWeeks: PastWeek[];
};

function formatShortDate(date: DateKey): string {
  const [, month, day] = date.split('-');
  return `${day}.${month}`;
}

function formatGoalWeekLabel(week: GoalWeek, goalMs: number): string {
  const status = week.met ? 'osiągnięty' : 'nieosiągnięty';
  return `${formatShortDate(week.from)}–${formatDateKey(week.to)}: ${formatDuration(week.doneMs)} / ${formatDuration(goalMs)}, ${status}`;
}

function formatBarLabel(name: string, item: GoalProgress, percent: number): string {
  return `${name}: ${formatDuration(item.doneMs)} z ${formatDuration(item.goalMs)} (${percent}%)`;
}

function cssVars(vars: Record<string, string | number>): React.CSSProperties {
  return vars as React.CSSProperties;
}

export function WeeklyGoalsPage() {
  const { goals } = useAppServices();
  const { subjects, error: subjectsLoadError } = useSubjectList();

  const [data, setData] = useState<GoalsData | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void Promise.all([goals.getWeek(), goals.getPastWeeks(GOAL_HISTORY_WEEKS)])
        .then(([nextWeek, nextPastWeeks]) => {
          if (!cancelled && seq === requestSeq) {
            setData({ week: nextWeek, pastWeeks: nextPastWeeks });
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
    const unsubscribe = goals.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [goals]);

  const subjectById = new Map<string, Subject>();
  for (const subject of subjects) {
    subjectById.set(subject.id, subject);
  }

  const hasLoadError = loadError || subjectsLoadError;
  const week = data?.week ?? null;
  const items = week ? goalProgress(subjects, week.bySubjectMs) : [];
  const chart = goalChart(items);
  const history = data ? goalHistory(subjects, data.pastWeeks) : [];

  return (
    <section className="goals-section" aria-labelledby="goals-heading">
      <h2 className="section-heading" id="goals-heading">
        Cele tygodniowe
      </h2>

      {hasLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {week ? (
        <div className="goals-card">
          <p className="goals-range">
            {`Tydzień ${formatDateKey(week.from)}–${formatDateKey(week.to)}`}
          </p>

          {items.length === 0 ? (
            <p className="goals-empty">{EMPTY_GOALS_MESSAGE}</p>
          ) : (
            <>
              <p className="goals-summary">
                {`Zrealizowano ${chart.met} z ${chart.total} celów (${chart.percent}%)`}
              </p>

              <figure
                className="goals-chart"
                aria-labelledby="goals-chart-caption"
                style={cssVars({ '--bar-count': chart.total })}
              >
                <figcaption id="goals-chart-caption" className="visually-hidden">
                  {CHART_CAPTION}
                </figcaption>
                <div className="goals-chart-plot">
                  <div
                    className="goals-chart-line"
                    aria-hidden="true"
                    style={cssVars({ '--goal-line': chart.goalLine })}
                  >
                    <span className="goals-chart-line-label">100%</span>
                  </div>
                  <ul className="goals-chart-bars">
                    {chart.bars.map((bar, index) => {
                      const item = items[index];
                      const subject = subjectById.get(bar.subjectId);
                      if (!item || !subject) {
                        return null;
                      }

                      const percent = Math.round(bar.ratio * 100);
                      const met = bar.ratio >= 1;

                      return (
                        <li className="goals-chart-item" key={bar.subjectId}>
                          <a
                            className={met ? 'goals-chart-link is-met' : 'goals-chart-link'}
                            href={routeHref({ view: 'subject', subjectId: subject.id })}
                            title={subject.name}
                            aria-label={formatBarLabel(subject.name, item, percent)}
                          >
                            <span className="goals-chart-track">
                              <span className="goals-chart-value">
                                {met ? (
                                  <span className="goals-chart-check" aria-hidden="true">
                                    ✓
                                  </span>
                                ) : null}
                                {`${percent}%`}
                              </span>
                              <span
                                className="goals-chart-bar"
                                style={cssVars({
                                  '--bar-height': bar.height,
                                  '--bar-color': subject.color,
                                })}
                              />
                            </span>
                            <span className="goals-chart-name">{subject.name}</span>
                          </a>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </figure>

              <button
                className="btn btn-secondary goals-history-btn"
                type="button"
                aria-haspopup="dialog"
                onClick={() => {
                  setHistoryOpen(true);
                }}
              >
                Historia celów
              </button>
            </>
          )}
        </div>
      ) : null}

      <Dialog
        open={historyOpen}
        title="Historia celów"
        labelledBy="goals-history-heading"
        onClose={() => {
          setHistoryOpen(false);
        }}
      >
        <div className="goals-history-panel">
          <ul className="goals-history-subjects">
            {history.map((entry) => {
              const subject = subjectById.get(entry.subjectId);
              if (!subject) {
                return null;
              }

              return (
                <li className="goals-history-subject" key={entry.subjectId}>
                  <span className="goals-history-subject-name">
                    <span
                      className="subject-color-dot"
                      aria-hidden="true"
                      style={{ backgroundColor: subject.color }}
                    />
                    <span>{subject.name}</span>
                  </span>
                  {entry.weeks.length === 0 ? (
                    <p className="goals-history-count">{EMPTY_HISTORY_MESSAGE}</p>
                  ) : (
                    <div className="goals-history">
                      <ol className="goals-history-list" aria-label={`Historia: ${subject.name}`}>
                        {entry.weeks.map((goalWeek) => {
                          const label = formatGoalWeekLabel(goalWeek, entry.goalMs);
                          return (
                            <li
                              className="goals-history-mark"
                              key={goalWeek.from}
                              title={label}
                              style={{
                                borderColor: subject.color,
                                backgroundColor: goalWeek.met ? subject.color : 'transparent',
                              }}
                            >
                              <span className="visually-hidden">{label}</span>
                            </li>
                          );
                        })}
                      </ol>
                      <span className="goals-history-count">
                        {`Ostatnie tygodnie: ${entry.metCount} z ${entry.weeks.length}`}
                      </span>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          <p className="goals-history-note">{HISTORY_NOTE_MESSAGE}</p>
        </div>
      </Dialog>
    </section>
  );
}
