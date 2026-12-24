import {
  doneTopics,
  normalizeTopicText,
  openTopics,
  topicCounts,
  type DoneTopic,
  type OpenTopic,
  type ReviewTopic,
  type StudySession,
  type TopicCounts,
  type TopicTextError,
} from '../domain/index.ts';
import type { ChangeEmitter } from './events.ts';
import type { AppDeps } from './subjects.ts';
import { resolveTimeZone } from './timeZone.ts';

export type AddTopicResult =
  { ok: true; topic: ReviewTopic } | { ok: false; error: TopicTextError | 'subjectUnavailable' };

export type UpdateTopicResult =
  { ok: true; topic: ReviewTopic } | { ok: false; error: TopicTextError };

export type TopicService = {
  listOpen(subjectId: string): Promise<OpenTopic[]>;
  listDone(subjectId: string): Promise<DoneTopic[]>;
  countBySubject(): Promise<Record<string, TopicCounts>>;
  add(subjectId: string, text: string): Promise<AddTopicResult>;
  updateText(topicId: string, text: string): Promise<UpdateTopicResult>;
  remove(topicId: string): Promise<ReviewTopic>;
  restore(topic: ReviewTopic): Promise<void>;
  setDone(sessionId: string, done: boolean): Promise<void>;
  setTopicDone(topicId: string, done: boolean): Promise<void>;
  subscribe(listener: () => void): () => void;
};

export function createTopicService(deps: AppDeps, events: ChangeEmitter): TopicService {
  const { repos, now, newId } = deps;

  function loadAll() {
    return Promise.all([repos.sessions.listAll(), repos.topics.listAll()]);
  }

  return {
    async listOpen(subjectId) {
      const [sessions, topics] = await loadAll();
      return openTopics(sessions, subjectId, resolveTimeZone(deps), topics);
    },

    async listDone(subjectId) {
      const [sessions, topics] = await loadAll();
      return doneTopics(sessions, subjectId, resolveTimeZone(deps), topics);
    },

    async countBySubject() {
      const [sessions, topics] = await loadAll();
      return topicCounts(sessions, topics);
    },

    async add(subjectId, text) {
      const subject = await repos.subjects.get(subjectId);
      if (!subject || subject.archivedAt !== undefined) {
        return { ok: false, error: 'subjectUnavailable' };
      }

      const normalized = normalizeTopicText(text);
      if (!normalized.ok) {
        return { ok: false, error: normalized.error };
      }

      const topic: ReviewTopic = {
        id: newId(),
        subjectId,
        text: normalized.text,
        createdAt: now(),
      };
      await repos.topics.save(topic);
      events.emit();
      return { ok: true, topic };
    },

    async updateText(topicId, text) {
      const current = await repos.topics.get(topicId);
      if (!current) {
        throw new Error(`Review topic not found: ${topicId}`);
      }

      const normalized = normalizeTopicText(text);
      if (!normalized.ok) {
        return { ok: false, error: normalized.error };
      }

      if (normalized.text === current.text) {
        return { ok: true, topic: current };
      }

      const updated: ReviewTopic = { ...current, text: normalized.text };
      await repos.topics.save(updated);
      events.emit();
      return { ok: true, topic: updated };
    },

    async remove(topicId) {
      const current = await repos.topics.get(topicId);
      if (!current) {
        throw new Error(`Review topic not found: ${topicId}`);
      }

      await repos.topics.delete(topicId);
      events.emit();
      return current;
    },

    async restore(topic) {
      await repos.topics.save(topic);
      events.emit();
    },

    async setDone(sessionId, done) {
      const current = await repos.sessions.get(sessionId);
      if (!current || current.endedAt === undefined || current.note === undefined) {
        throw new Error(`Finished session with note not found: ${sessionId}`);
      }

      if (done) {
        if (current.noteDoneAt !== undefined) {
          return;
        }
        await repos.sessions.save({ ...current, noteDoneAt: now() });
        events.emit();
        return;
      }

      const withoutDone: StudySession = { ...current };
      delete withoutDone.noteDoneAt;
      await repos.sessions.save(withoutDone);
      events.emit();
    },

    async setTopicDone(topicId, done) {
      const current = await repos.topics.get(topicId);
      if (!current) {
        throw new Error(`Review topic not found: ${topicId}`);
      }

      if (done) {
        if (current.doneAt !== undefined) {
          return;
        }
        await repos.topics.save({ ...current, doneAt: now() });
        events.emit();
        return;
      }

      const withoutDone: ReviewTopic = { ...current };
      delete withoutDone.doneAt;
      await repos.topics.save(withoutDone);
      events.emit();
    },

    subscribe(listener) {
      return events.subscribe(listener);
    },
  };
}
