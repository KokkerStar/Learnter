import type React from 'react';
import { useEffect, useState } from 'react';
import type { StatsOverview } from '../../app/index.ts';
import { DAY_PARTS, type DateKey, type DayPart } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { formatDateKey, formatDuration } from '../format.ts';

const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';
const EMPTY_STATS_MESSAGE = 'Brak danych do statystyk. Zacznij sesję, a pojawią się tutaj.';

const WEEKDAY_LABELS = ['Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd'] as const;

const DAY_PART_LABELS: Record<DayPart, string> = {
  morning: 'Rano (5–12)',
  afternoon: 'Popołudnie (12–17)',
  evening: 'Wieczór (17–22)',
  night: 'Noc (22–5)',
};

function formatShortDate(date: DateKey): string {
  const [, month, day] = date.split('-');
  return `${day}.${month}`;
}

function cssVars(vars: Record<string, string | number>): React.CSSProperties {
  return vars as React.CSSProperties;
}

function sharePercent(ms: number, totalMs: number): number {
  if (totalMs <= 0) {
    return 0;
  }
  return Math.round((ms / totalMs) * 100);
}

export function StatsPanel({ active }: { active: boolean }): React.JSX.Element {
  const { stats } = useAppServices();
  const [overview, setOverview] = useState<StatsOverview | null>(null);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    if (!active) {
      return;
    }

    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void stats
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
    const unsubscribe = stats.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [active, stats]);

  const currentWeek = overview ? overview.weeks[overview.weeks.length - 1] : undefined;
  const maxWeekMs = overview
    ? Math.max(overview.averageWeekMs, ...overview.weeks.map((week) => week.ms))
    : 0;
  const averageLineRatio = overview && maxWeekMs > 0 ? overview.averageWeekMs / maxWeekMs : 0;

  const weekdayTotalMs = overview ? overview.weekdayMs.reduce((acc, ms) => acc + ms, 0) : 0;
  const maxWeekdayMs = overview ? Math.max(0, ...overview.weekdayMs) : 0;

  const dayPartTotalMs = overview
    ? DAY_PARTS.reduce((acc, part) => acc + overview.dayParts[part], 0)
    : 0;
  const maxDayPartMs = overview
    ? Math.max(0, ...DAY_PARTS.map((part) => overview.dayParts[part]))
    : 0;

  return (
    <div className="stats-panel">
      {loadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {overview && !overview.hasData ? <p className="stats-empty">{EMPTY_STATS_MESSAGE}</p> : null}

      {overview && overview.hasData ? (
        <div className="stats-sections">
          <section className="stats-block" aria-labelledby="stats-weeks-heading">
            <h3 id="stats-weeks-heading" className="stats-subheading">
              Ostatnie 12 tygodni
            </h3>
            <p className="stats-summary">
              {`Średnio ${formatDuration(overview.averageWeekMs)} tygodniowo · ten tydzień: ${formatDuration(currentWeek?.ms ?? 0)}`}
            </p>
            <div className="stats-weeks-chart">
              <div className="stats-weeks-plot">
                {overview.averageWeekMs > 0 ? (
                  <div
                    className="stats-weeks-avg-line"
                    aria-hidden="true"
                    style={cssVars({ '--avg-line': averageLineRatio })}
                  >
                    <span className="stats-weeks-avg-label">śr.</span>
                  </div>
                ) : null}
                <ul className="stats-weeks-bars" aria-label="Ostatnie 12 tygodni">
                  {overview.weeks.map((week, index) => {
                    const isCurrent = index === overview.weeks.length - 1;
                    const heightRatio = maxWeekMs > 0 ? week.ms / maxWeekMs : 0;
                    const accessibleText = `Tydzień ${formatShortDate(week.from)}–${formatDateKey(week.to)}: ${formatDuration(week.ms)}`;

                    return (
                      <li className="stats-week-item" key={week.from} title={accessibleText}>
                        <span className="visually-hidden">{accessibleText}</span>
                        <span className="stats-week-track" aria-hidden="true">
                          <span
                            className={isCurrent ? 'stats-week-bar is-current' : 'stats-week-bar'}
                            style={cssVars({ '--bar-height': heightRatio })}
                          />
                        </span>
                        <span className="stats-week-label" aria-hidden="true">
                          {formatShortDate(week.from)}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </div>
          </section>

          <section className="stats-block" aria-labelledby="stats-weekdays-heading">
            <h3 id="stats-weekdays-heading" className="stats-subheading">
              Dni tygodnia (12 tygodni)
            </h3>
            <ul className="stats-rows stats-rows-weekdays" aria-label="Dni tygodnia (12 tygodni)">
              {WEEKDAY_LABELS.map((label, index) => {
                const ms = overview.weekdayMs[index] ?? 0;
                const widthPercent = maxWeekdayMs > 0 ? (ms / maxWeekdayMs) * 100 : 0;
                const percent = sharePercent(ms, weekdayTotalMs);

                return (
                  <li className="stats-row" key={label}>
                    <span className="stats-row-label">{label}</span>
                    <span className="stats-row-track" aria-hidden="true">
                      <span className="stats-row-fill" style={{ width: `${widthPercent}%` }} />
                    </span>
                    <span className="stats-row-value">{`${formatDuration(ms)} (${percent}%)`}</span>
                  </li>
                );
              })}
            </ul>
          </section>

          <section className="stats-block" aria-labelledby="stats-dayparts-heading">
            <h3 id="stats-dayparts-heading" className="stats-subheading">
              Pora dnia (30 dni)
            </h3>
            <ul className="stats-rows stats-rows-dayparts" aria-label="Pora dnia (30 dni)">
              {DAY_PARTS.map((part) => {
                const ms = overview.dayParts[part];
                const widthPercent = maxDayPartMs > 0 ? (ms / maxDayPartMs) * 100 : 0;
                const percent = sharePercent(ms, dayPartTotalMs);

                return (
                  <li className="stats-row stats-row-stacked" key={part}>
                    <div className="stats-row-header">
                      <span className="stats-row-label">{DAY_PART_LABELS[part]}</span>
                      <span className="stats-row-value">{`${formatDuration(ms)} (${percent}%)`}</span>
                    </div>
                    <span className="stats-row-track" aria-hidden="true">
                      <span className="stats-row-fill" style={{ width: `${widthPercent}%` }} />
                    </span>
                  </li>
                );
              })}
            </ul>
          </section>
        </div>
      ) : null}
    </div>
  );
}
