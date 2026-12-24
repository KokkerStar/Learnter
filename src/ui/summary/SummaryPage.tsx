import { useEffect, useState } from 'react';
import { SUMMARY_PERIODS, type SummaryOverview } from '../../app/index.ts';
import { subjectBreakdown, type Period, type Subject } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { Dialog } from '../common/Dialog.tsx';
import { formatDateKey, formatDuration } from '../format.ts';
import { StatsPanel } from '../stats/StatsPanel.tsx';
import { useSubjectList } from '../subjects/useSubjectList.ts';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';
const EMPTY_BREAKDOWN_MESSAGE = 'Brak nauki w tym okresie.';
const UNKNOWN_SUBJECT_LABEL = 'Nieznany przedmiot';
const UNKNOWN_SUBJECT_COLOR = 'var(--border-strong)';

const TILE_LABELS: Record<Period, string> = {
  today: 'Dziś',
  '7d': 'Ostatnie 7 dni',
  '30d': 'Ostatnie 30 dni',
  all: 'Łącznie',
};

const BUTTON_LABELS: Record<Period, string> = {
  today: 'Dziś',
  '7d': '7 dni',
  '30d': '30 dni',
  all: 'Łącznie',
};

export function SummaryPage() {
  const { summary } = useAppServices();
  const { subjects, error: subjectsLoadError } = useSubjectList();

  const [overview, setOverview] = useState<SummaryOverview | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [period, setPeriod] = useState<Period>('7d');
  const [statsOpen, setStatsOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void summary
        .getOverview()
        .then((nextOverview) => {
          if (!cancelled && seq === requestSeq) {
            setOverview(nextOverview);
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
    const unsubscribe = summary.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [summary]);

  const subjectById = new Map<string, Subject>();
  for (const subject of subjects) {
    subjectById.set(subject.id, subject);
  }

  const hasLoadError = loadError || subjectsLoadError;
  const selectedSummary = overview ? overview[period] : null;
  const breakdown = selectedSummary ? subjectBreakdown(selectedSummary.bySubjectMs) : [];
  const maxMs = breakdown[0]?.ms ?? 0;

  return (
    <section className="summary-section" aria-labelledby="summary-heading">
      <h2 className="section-heading" id="summary-heading">
        Podsumowanie
      </h2>

      {hasLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {overview && selectedSummary ? (
        <>
          <dl className="summary-tiles">
            {SUMMARY_PERIODS.map((itemPeriod) => (
              <div className="summary-tile" key={itemPeriod}>
                <dt className="summary-tile-label">{TILE_LABELS[itemPeriod]}</dt>
                <dd className="summary-tile-value">
                  {formatDuration(overview[itemPeriod].totalMs)}
                </dd>
              </div>
            ))}
          </dl>

          <button
            className="btn btn-secondary summary-stats-btn"
            type="button"
            aria-haspopup="dialog"
            onClick={() => setStatsOpen(true)}
          >
            Statystyki
          </button>

          <div className="summary-card">
            <div className="summary-controls">
              <div className="summary-period-group" role="group" aria-label="Okres">
                {SUMMARY_PERIODS.map((itemPeriod) => (
                  <button
                    key={itemPeriod}
                    type="button"
                    className="summary-period-btn"
                    aria-pressed={period === itemPeriod}
                    onClick={() => setPeriod(itemPeriod)}
                  >
                    {BUTTON_LABELS[itemPeriod]}
                  </button>
                ))}
              </div>
              <p className="summary-range">
                {selectedSummary.from === selectedSummary.to
                  ? formatDateKey(selectedSummary.from)
                  : `${formatDateKey(selectedSummary.from)}–${formatDateKey(selectedSummary.to)}`}
              </p>
            </div>

            {breakdown.length === 0 ? (
              <p className="summary-empty">{EMPTY_BREAKDOWN_MESSAGE}</p>
            ) : (
              <ul className="summary-breakdown" aria-label="Podział na przedmioty">
                {breakdown.map((item) => {
                  const subject = subjectById.get(item.subjectId);
                  const subjectName = subject
                    ? subject.archivedAt !== undefined
                      ? `${subject.name} (archiwum)`
                      : subject.name
                    : UNKNOWN_SUBJECT_LABEL;
                  const subjectColor = subject?.color ?? UNKNOWN_SUBJECT_COLOR;
                  const barWidth = maxMs > 0 ? `${(item.ms / maxMs) * 100}%` : '0%';
                  const percentLabel = `${Math.round(item.share * 100)}%`;

                  return (
                    <li className="summary-breakdown-item" key={item.subjectId}>
                      <div className="summary-breakdown-row">
                        <span className="summary-subject">
                          <span
                            className="subject-color-dot"
                            aria-hidden="true"
                            style={{ backgroundColor: subjectColor }}
                          />
                          <span className="summary-subject-name">{subjectName}</span>
                        </span>
                        <span className="summary-subject-values">
                          <span className="summary-subject-duration">
                            {formatDuration(item.ms)}
                          </span>
                          <span className="summary-subject-share">{percentLabel}</span>
                        </span>
                      </div>
                      <div className="summary-bar-track" aria-hidden="true">
                        <div
                          className="summary-bar-fill"
                          style={{ width: barWidth, backgroundColor: subjectColor }}
                        />
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </>
      ) : null}

      <Dialog
        open={statsOpen}
        title="Statystyki"
        labelledBy="stats-heading"
        onClose={() => setStatsOpen(false)}
      >
        <StatsPanel active={statsOpen} />
      </Dialog>
    </section>
  );
}
