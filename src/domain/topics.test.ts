import { describe, expect, it } from 'vitest';
import { doneTopics, normalizeTopicText, openTopics, topicCounts } from './topics.ts';
import type { ReviewTopic, StudySession } from './types.ts';

const MIN = 60 * 1000;
const TZ = 'Europe/Warsaw';

function finishedSession(
  id: string,
  subjectId: string,
  startedAt: number,
  extra?: Partial<StudySession>,
): StudySession {
  return {
    id,
    subjectId,
    startedAt,
    endedAt: startedAt + 30 * MIN,
    pausedMs: 0,
    source: 'manual',
    ...extra,
  };
}

describe('openTopics', () => {
  it('O1: returns empty array for empty sessions list', () => {
    expect(openTopics([], 'A', TZ)).toEqual([]);
  });

  it('O2: filters finished sessions with note for given subject and sorts by startedAt descending', () => {
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', Date.UTC(2026, 5, 10, 10, 0), { note: 'x' }),
      finishedSession('s2', 'A', Date.UTC(2026, 5, 12, 10, 0), { note: 'y' }),
      finishedSession('s3', 'A', Date.UTC(2026, 5, 13, 10, 0)),
      finishedSession('s4', 'B', Date.UTC(2026, 5, 11, 10, 0), { note: 'z' }),
    ];

    expect(openTopics(sessions, 'A', TZ)).toEqual([
      { kind: 'session', sessionId: 's2', note: 'y', date: '2026-06-12' },
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-10' },
    ]);
  });

  it('O3: excludes mastered sessions and active sessions with note', () => {
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', Date.UTC(2026, 5, 10, 10, 0), {
        note: 'x',
        noteDoneAt: Date.UTC(2026, 5, 11, 10, 0),
      }),
      {
        id: 's2',
        subjectId: 'A',
        startedAt: Date.UTC(2026, 5, 14, 10, 0),
        pausedMs: 0,
        source: 'timer',
        note: 'w',
      },
    ];

    expect(openTopics(sessions, 'A', TZ)).toEqual([]);
  });

  it('O4: derives topic date from startedAt in the given timeZone', () => {
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', Date.UTC(2026, 5, 9, 22, 30), { note: 'x' }),
    ];

    expect(openTopics(sessions, 'A', 'Europe/Warsaw')).toEqual([
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-10' },
    ]);
    expect(openTopics(sessions, 'A', 'America/Los_Angeles')).toEqual([
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-09' },
    ]);
  });

  it('N1: normalizes topic text and enforces non-empty and 200-char limit', () => {
    expect(normalizeTopicText('  całki  ')).toEqual({ ok: true, text: 'całki' });
    expect(normalizeTopicText('   ')).toEqual({ ok: false, error: 'textEmpty' });
    expect(normalizeTopicText('a'.repeat(201))).toEqual({ ok: false, error: 'textTooLong' });
    expect(normalizeTopicText('a'.repeat(200))).toEqual({ ok: true, text: 'a'.repeat(200) });
  });

  it('N2: merges open subject topics with session notes ordered newest first', () => {
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', Date.UTC(2026, 5, 10, 10, 0), { note: 'x' }),
    ];
    const topics: ReviewTopic[] = [
      {
        id: 't1',
        subjectId: 'A',
        text: 't',
        createdAt: Date.UTC(2026, 5, 11, 8, 0),
      },
      {
        id: 't2',
        subjectId: 'A',
        text: 'u',
        createdAt: Date.UTC(2026, 5, 12, 8, 0),
        doneAt: Date.UTC(2026, 5, 13, 8, 0),
      },
      {
        id: 't3',
        subjectId: 'B',
        text: 'v',
        createdAt: Date.UTC(2026, 5, 12, 9, 0),
      },
    ];

    expect(openTopics(sessions, 'A', TZ, topics)).toEqual([
      { kind: 'subject', topicId: 't1', note: 't', date: '2026-06-11' },
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-10' },
    ]);
  });

  it('N3: defaults fourth topics argument to empty list', () => {
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', Date.UTC(2026, 5, 10, 10, 0), { note: 'x' }),
    ];

    expect(openTopics(sessions, 'A', TZ)).toEqual([
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-10' },
    ]);
  });
});

describe('doneTopics', () => {
  it('T29-D1: returns only mastered items of the subject, most recently mastered first', () => {
    const day = (d: number) => Date.UTC(2026, 5, d, 10, 0);
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', day(1), { note: 'x', noteDoneAt: day(12) }),
      finishedSession('s2', 'A', day(2), { note: 'open' }),
      finishedSession('s3', 'B', day(3), { note: 'other', noteDoneAt: day(13) }),
      finishedSession('s4', 'A', day(4)),
      { id: 's5', subjectId: 'A', startedAt: day(14), pausedMs: 0, source: 'timer', note: 'run' },
    ];
    const topics: ReviewTopic[] = [
      { id: 't1', subjectId: 'A', text: 'y', createdAt: day(5), doneAt: day(13) },
      { id: 't2', subjectId: 'A', text: 'z', createdAt: day(9), doneAt: day(10) },
      { id: 't3', subjectId: 'A', text: 'open too', createdAt: day(6) },
    ];

    expect(doneTopics(sessions, 'A', TZ, topics)).toEqual([
      { kind: 'subject', topicId: 't1', note: 'y', date: '2026-06-05', doneDate: '2026-06-13' },
      { kind: 'session', sessionId: 's1', note: 'x', date: '2026-06-01', doneDate: '2026-06-12' },
      { kind: 'subject', topicId: 't2', note: 'z', date: '2026-06-09', doneDate: '2026-06-10' },
    ]);
    expect(doneTopics([], 'A', TZ)).toEqual([]);
  });

  it('T29-D2: derives doneDate in the given time zone', () => {
    const topics: ReviewTopic[] = [
      {
        id: 't1',
        subjectId: 'A',
        text: 'y',
        createdAt: Date.UTC(2026, 5, 1, 12, 0),
        doneAt: Date.UTC(2026, 5, 9, 22, 30),
      },
    ];
    expect(doneTopics([], 'A', 'Europe/Warsaw', topics)[0]?.doneDate).toBe('2026-06-10');
    expect(doneTopics([], 'A', 'America/Los_Angeles', topics)[0]?.doneDate).toBe('2026-06-09');
  });
});

describe('topicCounts', () => {
  it('T29-D3: counts open and mastered items per subject and skips subjects without notes', () => {
    const start = Date.UTC(2026, 5, 10, 10, 0);
    const sessions: StudySession[] = [
      finishedSession('s1', 'A', start, { note: 'x' }),
      finishedSession('s2', 'A', start, { note: 'y', noteDoneAt: start }),
      finishedSession('s3', 'C', start),
      { id: 's4', subjectId: 'D', startedAt: start, pausedMs: 0, source: 'timer', note: 'run' },
    ];
    const topics: ReviewTopic[] = [
      { id: 't1', subjectId: 'A', text: 'a', createdAt: start },
      { id: 't2', subjectId: 'B', text: 'b', createdAt: start, doneAt: start },
    ];
    expect(topicCounts(sessions, topics)).toEqual({
      A: { open: 2, done: 1 },
      B: { open: 0, done: 1 },
    });
    expect(topicCounts([])).toEqual({});
  });
});
