import { toDateKey } from './time.ts';
import type { DateKey, ReviewTopic, StudySession } from './types.ts';

export const TOPIC_TEXT_MAX = 200;

export type TopicTextError = 'textEmpty' | 'textTooLong';

export function normalizeTopicText(
  text: string,
): { ok: true; text: string } | { ok: false; error: TopicTextError } {
  const trimmed = text.trim();
  if (trimmed.length === 0) {
    return { ok: false, error: 'textEmpty' };
  }
  if (trimmed.length > TOPIC_TEXT_MAX) {
    return { ok: false, error: 'textTooLong' };
  }
  return { ok: true, text: trimmed };
}

export type OpenTopic =
  | { kind: 'session'; sessionId: string; note: string; date: DateKey }
  | { kind: 'subject'; topicId: string; note: string; date: DateKey };

export type DoneTopic = OpenTopic & { doneDate: DateKey };

export type TopicCounts = { open: number; done: number };

type NotedSession = StudySession & {
  endedAt: number;
  note: string;
};

function isNotedSession(session: StudySession): session is NotedSession {
  return session.endedAt !== undefined && session.note !== undefined;
}

function fromSession(session: NotedSession, timeZone: string): OpenTopic {
  return {
    kind: 'session',
    sessionId: session.id,
    note: session.note,
    date: toDateKey(session.startedAt, timeZone),
  };
}

function fromTopic(topic: ReviewTopic, timeZone: string): OpenTopic {
  return {
    kind: 'subject',
    topicId: topic.id,
    note: topic.text,
    date: toDateKey(topic.createdAt, timeZone),
  };
}

type Timed<T> = {
  time: number;
  item: T;
};

function newestFirst<T>(entries: Timed<T>[]): T[] {
  return entries.sort((a, b) => b.time - a.time).map((entry) => entry.item);
}

export function openTopics(
  sessions: StudySession[],
  subjectId: string,
  timeZone: string,
  topics: ReviewTopic[] = [],
): OpenTopic[] {
  const entries: Timed<OpenTopic>[] = [];

  for (const session of sessions) {
    if (
      session.subjectId === subjectId &&
      isNotedSession(session) &&
      session.noteDoneAt === undefined
    ) {
      entries.push({ time: session.startedAt, item: fromSession(session, timeZone) });
    }
  }

  for (const topic of topics) {
    if (topic.subjectId === subjectId && topic.doneAt === undefined) {
      entries.push({ time: topic.createdAt, item: fromTopic(topic, timeZone) });
    }
  }

  return newestFirst(entries);
}

export function doneTopics(
  sessions: StudySession[],
  subjectId: string,
  timeZone: string,
  topics: ReviewTopic[] = [],
): DoneTopic[] {
  const entries: Timed<DoneTopic>[] = [];

  function push(item: OpenTopic, doneAt: number) {
    entries.push({ time: doneAt, item: { ...item, doneDate: toDateKey(doneAt, timeZone) } });
  }

  for (const session of sessions) {
    if (
      session.subjectId === subjectId &&
      isNotedSession(session) &&
      session.noteDoneAt !== undefined
    ) {
      push(fromSession(session, timeZone), session.noteDoneAt);
    }
  }

  for (const topic of topics) {
    if (topic.subjectId === subjectId && topic.doneAt !== undefined) {
      push(fromTopic(topic, timeZone), topic.doneAt);
    }
  }

  return newestFirst(entries);
}

export function topicCounts(
  sessions: StudySession[],
  topics: ReviewTopic[] = [],
): Record<string, TopicCounts> {
  const counts: Record<string, TopicCounts> = {};

  function count(subjectId: string, done: boolean) {
    const entry = (counts[subjectId] ??= { open: 0, done: 0 });
    entry[done ? 'done' : 'open'] += 1;
  }

  for (const session of sessions) {
    if (isNotedSession(session)) {
      count(session.subjectId, session.noteDoneAt !== undefined);
    }
  }
  for (const topic of topics) {
    count(topic.subjectId, topic.doneAt !== undefined);
  }

  return counts;
}
