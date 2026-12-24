import { describe, expect, it, vi } from 'vitest';
import { createMemoryRepositories } from '../storage/index.ts';
import { createAppServices } from './index.ts';

const MIN = 60 * 1000;
const HOUR = 60 * MIN;

function setup() {
  let clock = Date.UTC(2026, 5, 14, 12, 0);
  let seq = 0;
  const repos = createMemoryRepositories();
  const services = createAppServices({
    repos,
    now: () => clock,
    newId: () => `id-${++seq}`,
    timeZone: () => 'Europe/Warsaw',
  });
  const listener = vi.fn();
  const unsubscribe = services.topics.subscribe(listener);

  return {
    repos,
    services,
    listener,
    unsubscribe,
    getClock: () => clock,
    advance: (ms: number) => {
      clock += ms;
    },
  };
}

describe('topic service', () => {
  it('Q1: marks open topic done with current clock, removes it from listOpen, and emits', async () => {
    const { repos, services, listener, getClock } = setup();
    const start = Date.UTC(2026, 5, 10, 10, 0);
    await repos.sessions.save({
      id: 'ses-1',
      subjectId: 'A',
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
      note: 'x',
    });

    await services.topics.setDone('ses-1', true);

    const saved = await repos.sessions.get('ses-1');
    expect(saved?.noteDoneAt).toBe(getClock());
    expect(await services.topics.listOpen('A')).toEqual([]);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('Q2: keeps existing noteDoneAt unchanged when setDone(true) is called again', async () => {
    const { repos, services, listener, getClock } = setup();
    const start = Date.UTC(2026, 5, 10, 10, 0);
    const doneAt = getClock() - HOUR;
    await repos.sessions.save({
      id: 'ses-1',
      subjectId: 'A',
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
      note: 'x',
      noteDoneAt: doneAt,
    });

    await services.topics.setDone('ses-1', true);

    const saved = await repos.sessions.get('ses-1');
    expect(saved?.noteDoneAt).toBe(doneAt);
    expect(listener).not.toHaveBeenCalled();
  });

  it('Q3: removes noteDoneAt key on setDone(false) and restores topic in listOpen', async () => {
    const { repos, services, listener } = setup();
    const start = Date.UTC(2026, 5, 10, 10, 0);
    await repos.sessions.save({
      id: 'ses-1',
      subjectId: 'A',
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
      note: 'x',
    });

    await services.topics.setDone('ses-1', true);
    listener.mockClear();

    await services.topics.setDone('ses-1', false);

    const saved = await repos.sessions.get('ses-1');
    expect(saved).toBeDefined();
    expect(saved && 'noteDoneAt' in saved).toBe(false);
    expect(await services.topics.listOpen('A')).toEqual([
      { kind: 'session', sessionId: 'ses-1', note: 'x', date: '2026-06-10' },
    ]);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('Q4: rejects setDone for missing session, session without note, and active session', async () => {
    const { repos, services } = setup();
    const start = Date.UTC(2026, 5, 10, 10, 0);
    await repos.sessions.save({
      id: 'ses-no-note',
      subjectId: 'A',
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
    });
    await repos.sessions.save({
      id: 'ses-active',
      subjectId: 'A',
      startedAt: Date.UTC(2026, 5, 14, 10, 0),
      pausedMs: 0,
      source: 'timer',
      note: 'w',
    });

    await expect(services.topics.setDone('missing', true)).rejects.toThrow();
    await expect(services.topics.setDone('ses-no-note', true)).rejects.toThrow();
    await expect(services.topics.setDone('ses-active', true)).rejects.toThrow();
  });

  it('L1: adds trimmed topic for active subject, lists it first in listOpen, and emits', async () => {
    const { repos, services, listener, getClock } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const start = Date.UTC(2026, 5, 10, 10, 0);
    await repos.sessions.save({
      id: 'ses-1',
      subjectId: math.subject.id,
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
      note: 'x',
    });

    const result = await services.topics.add(math.subject.id, '  całki ');

    expect(result).toEqual({
      ok: true,
      topic: {
        id: 'id-2',
        subjectId: math.subject.id,
        text: 'całki',
        createdAt: getClock(),
      },
    });
    expect(await services.topics.listOpen(math.subject.id)).toEqual([
      { kind: 'subject', topicId: 'id-2', note: 'całki', date: '2026-06-14' },
      { kind: 'session', sessionId: 'ses-1', note: 'x', date: '2026-06-10' },
    ]);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('L2: rejects empty text and archived or missing subjects without saving', async () => {
    const { repos, services, listener } = setup();
    const active = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    const archived = await services.subjects.create({ name: 'Fizyka', color: '#10b981' });
    if (!active.ok || !archived.ok) return;
    await services.subjects.archive(archived.subject.id);

    expect(await services.topics.add(active.subject.id, '')).toEqual({
      ok: false,
      error: 'textEmpty',
    });
    expect(await services.topics.add(archived.subject.id, 'Optyka')).toEqual({
      ok: false,
      error: 'subjectUnavailable',
    });
    expect(await services.topics.add('missing-subject', 'Optyka')).toEqual({
      ok: false,
      error: 'subjectUnavailable',
    });
    expect(await repos.topics.listAll()).toEqual([]);
    expect(listener).not.toHaveBeenCalled();
  });

  it('L3: marks subject topic done idempotently, restores it without doneAt key on false, and rejects missing id', async () => {
    const { repos, services, listener, getClock, advance } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const added = await services.topics.add(math.subject.id, 'Macierze');
    if (!added.ok) return;
    const topicId = added.topic.id;
    listener.mockClear();

    const firstDoneAt = getClock();
    await services.topics.setTopicDone(topicId, true);
    expect((await repos.topics.get(topicId))?.doneAt).toBe(firstDoneAt);
    expect(await services.topics.listOpen(math.subject.id)).toEqual([]);
    expect(listener).toHaveBeenCalledTimes(1);

    // Calling setTopicDone(true) again keeps doneAt unchanged and does not emit
    advance(HOUR);
    listener.mockClear();
    await services.topics.setTopicDone(topicId, true);
    expect((await repos.topics.get(topicId))?.doneAt).toBe(firstDoneAt);
    expect(listener).not.toHaveBeenCalled();

    // Calling setTopicDone(false) deletes doneAt key and restores topic to listOpen
    await services.topics.setTopicDone(topicId, false);
    const reopened = await repos.topics.get(topicId);
    expect(reopened).toBeDefined();
    expect(reopened && 'doneAt' in reopened).toBe(false);
    expect(await services.topics.listOpen(math.subject.id)).toEqual([
      { kind: 'subject', topicId, note: 'Macierze', date: '2026-06-14' },
    ]);
    expect(listener).toHaveBeenCalledTimes(1);

    await expect(services.topics.setTopicDone('missing-topic', true)).rejects.toThrow();
  });

  it('I1: updates trimmed topic text, preserves identity fields, updates listOpen, and emits', async () => {
    const { repos, services, listener, advance } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const added = await services.topics.add(math.subject.id, 'całki');
    if (!added.ok) return;
    const original = added.topic;
    advance(HOUR);
    listener.mockClear();

    const result = await services.topics.updateText(original.id, '  pochodne ');

    expect(result).toEqual({
      ok: true,
      topic: {
        id: original.id,
        subjectId: math.subject.id,
        text: 'pochodne',
        createdAt: original.createdAt,
      },
    });
    expect(await repos.topics.get(original.id)).toEqual({
      id: original.id,
      subjectId: math.subject.id,
      text: 'pochodne',
      createdAt: original.createdAt,
    });
    expect(await services.topics.listOpen(math.subject.id)).toEqual([
      { kind: 'subject', topicId: original.id, note: 'pochodne', date: '2026-06-14' },
    ]);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('I2: validates updateText errors, skips save and emit on unchanged text, and rejects missing id', async () => {
    const { repos, services, listener } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const added = await services.topics.add(math.subject.id, 'całki');
    if (!added.ok) return;
    const topicId = added.topic.id;
    listener.mockClear();

    const saveSpy = vi.spyOn(repos.topics, 'save');

    expect(await services.topics.updateText(topicId, '')).toEqual({
      ok: false,
      error: 'textEmpty',
    });
    expect(await services.topics.updateText(topicId, 'a'.repeat(201))).toEqual({
      ok: false,
      error: 'textTooLong',
    });
    expect(await services.topics.updateText(topicId, 'całki')).toEqual({
      ok: true,
      topic: added.topic,
    });
    expect(saveSpy).not.toHaveBeenCalled();
    expect(listener).not.toHaveBeenCalled();

    await expect(services.topics.updateText('missing-topic', 'pochodne')).rejects.toThrow();
  });

  it('I3: preserves doneAt when updating text of a done topic', async () => {
    const { repos, services, getClock, advance } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const added = await services.topics.add(math.subject.id, 'całki');
    if (!added.ok) return;
    const topicId = added.topic.id;

    advance(HOUR);
    const doneAt = getClock();
    await services.topics.setTopicDone(topicId, true);

    advance(HOUR);
    const result = await services.topics.updateText(topicId, 'pochodne');

    expect(result).toEqual({
      ok: true,
      topic: {
        id: topicId,
        subjectId: math.subject.id,
        text: 'pochodne',
        createdAt: added.topic.createdAt,
        doneAt,
      },
    });
    expect((await repos.topics.get(topicId))?.doneAt).toBe(doneAt);
  });

  it('I4: removes topic and restores identical object via restore, rejecting missing id on remove', async () => {
    const { repos, services, listener } = setup();
    const math = await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
    if (!math.ok) return;

    const added = await services.topics.add(math.subject.id, 'całki');
    if (!added.ok) return;
    const topicId = added.topic.id;
    listener.mockClear();

    const removed = await services.topics.remove(topicId);

    expect(removed).toEqual(added.topic);
    expect(await repos.topics.get(topicId)).toBeUndefined();
    expect(await services.topics.listOpen(math.subject.id)).toEqual([]);
    expect(listener).toHaveBeenCalledTimes(1);

    listener.mockClear();
    await services.topics.restore(removed);

    const restored = await repos.topics.get(topicId);
    expect(restored).toEqual(added.topic);
    expect(restored && 'doneAt' in restored).toBe(false);
    expect(await services.topics.listOpen(math.subject.id)).toEqual([
      { kind: 'subject', topicId, note: 'całki', date: '2026-06-14' },
    ]);
    expect(listener).toHaveBeenCalledTimes(1);

    await expect(services.topics.remove('missing')).rejects.toThrow();
  });

  it('T29-A1: listDone and countBySubject follow marking done and reopening', async () => {
    const { repos, services } = setup();
    const start = Date.UTC(2026, 5, 10, 10, 0);
    await repos.sessions.save({
      id: 'ses-1',
      subjectId: 'A',
      startedAt: start,
      endedAt: start + 30 * MIN,
      pausedMs: 0,
      source: 'manual',
      note: 'x',
    });
    await repos.topics.save({ id: 'top-1', subjectId: 'A', text: 'y', createdAt: start });
    expect(await services.topics.listDone('A')).toEqual([]);
    expect(await services.topics.countBySubject()).toEqual({ A: { open: 2, done: 0 } });

    await services.topics.setDone('ses-1', true);
    await services.topics.setTopicDone('top-1', true);
    expect((await services.topics.listDone('A')).map((item) => item.note).sort()).toEqual([
      'x',
      'y',
    ]);
    expect(await services.topics.countBySubject()).toEqual({ A: { open: 0, done: 2 } });

    await services.topics.setDone('ses-1', false);
    expect((await services.topics.listDone('A')).map((item) => item.note)).toEqual(['y']);
    expect(await services.topics.countBySubject()).toEqual({ A: { open: 1, done: 1 } });
  });
});
