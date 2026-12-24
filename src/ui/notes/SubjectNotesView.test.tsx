// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it } from 'vitest';
import { createAppServices, type AppServices } from '../../app/index.ts';
import { createMemoryRepositories, type Repositories } from '../../storage/index.ts';
import { App } from '../App.tsx';

const CLOCK = Date.UTC(2026, 5, 14, 12, 0);

afterEach(() => {
  cleanup();
  window.location.hash = '';
});

type Seed = (ctx: { repos: Repositories; services: AppServices }) => Promise<void>;

async function renderApp(hash: string, seed?: Seed) {
  let seq = 0;
  const repos = createMemoryRepositories();
  const services = createAppServices({
    repos,
    now: () => CLOCK,
    newId: () => `id-${++seq}`,
    timeZone: () => 'Europe/Warsaw',
  });
  await services.subjects.create({ name: 'Matematyka', color: '#3b82f6' });
  await services.subjects.create({ name: 'Fizyka', color: '#10b981' });
  if (seed) {
    await seed({ repos, services });
  }
  window.location.hash = hash;
  render(<App services={services} />);
  return { repos, services, user: userEvent.setup() };
}

const NOTES_HASH = '#/przedmiot/id-1/notatki';

function openRegion() {
  return screen.findByRole('region', { name: 'Do powtórki' });
}

function doneRegion() {
  return screen.findByRole('region', { name: /^Opanowane/ });
}

describe('SubjectNotesView', () => {
  it('T29-V1: opens notes from the home card without a timer or a session', async () => {
    const { repos, services, user } = await renderApp('', async ({ services: s }) => {
      await s.topics.add('id-1', 'Całki');
    });

    await user.click(await screen.findByRole('button', { name: 'Notatki' }));
    const dialog = await screen.findByRole('dialog', { name: 'Notatki przedmiotów' });
    const link = await within(dialog).findByRole('link', { name: /^Matematyka/ });
    expect(link.textContent).toContain('Do powtórki: 1 · Opanowane: 0');
    expect(within(dialog).getByRole('link', { name: /^Fizyka/ }).textContent).toContain(
      'Brak notatek',
    );
    await user.click(link);

    const heading = await screen.findByRole('heading', { name: 'Notatki: Matematyka' });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(window.location.hash).toBe(NOTES_HASH);
    expect(await within(await openRegion()).findByText('Całki')).toBeTruthy();
    expect(screen.queryByRole('region', { name: 'Sesja' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Start' })).toBeNull();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(await services.timer.getActive()).toBeUndefined();
    expect(await repos.sessions.listAll()).toEqual([]);
  });

  it('T29-V2: adds a note and moves it to the mastered list when checked', async () => {
    const { repos, user } = await renderApp(NOTES_HASH);

    const open = await openRegion();
    await user.type(within(open).getByRole('textbox', { name: 'Nowe zagadnienie' }), 'Granice');
    await user.click(within(open).getByRole('button', { name: 'Dodaj' }));
    await user.click(await within(open).findByRole('checkbox', { name: 'Granice' }));

    const done = await doneRegion();
    const checkbox = (await within(done).findByRole('checkbox', {
      name: 'Granice',
    })) as HTMLInputElement;
    expect(checkbox.checked).toBe(true);
    expect(within(done).getByText('opanowane 14.06.2026')).toBeTruthy();
    expect(within(open).queryByRole('checkbox')).toBeNull();
    expect((await repos.topics.listAll())[0]).toMatchObject({ subjectId: 'id-1', doneAt: CLOCK });
  });

  it('T29-V3: reopens mastered items of both kinds and drops the stale undo', async () => {
    const { repos, user } = await renderApp(NOTES_HASH, async ({ repos: r, services }) => {
      await services.topics.add('id-1', 'Granice');
      await r.sessions.save({
        id: 'ses-1',
        subjectId: 'id-1',
        startedAt: CLOCK - 7_200_000,
        endedAt: CLOCK - 3_600_000,
        pausedMs: 0,
        source: 'manual',
        note: 'Z sesji',
        noteDoneAt: CLOCK - 1000,
      });
    });

    const open = await openRegion();
    await user.click(await within(open).findByRole('checkbox', { name: 'Granice' }));
    expect(await within(open).findByRole('button', { name: 'Cofnij' })).toBeTruthy();

    const done = await doneRegion();
    await user.click(await within(done).findByRole('checkbox', { name: 'Granice' }));
    expect(await within(open).findByRole('checkbox', { name: 'Granice' })).toBeTruthy();
    await waitFor(() => expect(within(open).queryByRole('button', { name: 'Cofnij' })).toBeNull());

    await user.click(await within(done).findByRole('checkbox', { name: 'Z sesji' }));
    expect(await within(open).findByRole('checkbox', { name: 'Z sesji' })).toBeTruthy();
    expect((await repos.sessions.get('ses-1'))?.noteDoneAt).toBeUndefined();
    expect(document.activeElement?.textContent).toBe('Opanowane');
  });

  it('T29-V4: shows both empty states and the add form for a subject without notes', async () => {
    await renderApp(NOTES_HASH);
    const open = await openRegion();
    expect(await within(open).findByText('Brak zagadnień do powtórki.')).toBeTruthy();
    expect(within(open).getByRole('textbox', { name: 'Nowe zagadnienie' })).toBeTruthy();
    expect(
      await within(await doneRegion()).findByText('Nie masz jeszcze opanowanych zagadnień.'),
    ).toBeTruthy();
  });

  it('T29-V5: lists archived subjects only with notes and lets them be browsed and checked', async () => {
    const { user } = await renderApp('', async ({ services }) => {
      await services.topics.add('id-1', 'Całki');
      await services.subjects.archive('id-1');
      await services.subjects.archive('id-2');
    });

    await user.click(await screen.findByRole('button', { name: 'Notatki' }));
    const dialog = await screen.findByRole('dialog', { name: 'Notatki przedmiotów' });
    const link = await within(dialog).findByRole('link', { name: /^Matematyka \(archiwum\)/ });
    expect(within(dialog).queryByRole('link', { name: /Fizyka/ })).toBeNull();
    await user.click(link);

    expect(await screen.findByText(/Przedmiot jest w archiwum/)).toBeTruthy();
    const open = await openRegion();
    expect(within(open).queryByRole('textbox', { name: 'Nowe zagadnienie' })).toBeNull();
    expect(screen.queryByRole('link', { name: 'Otwórz przedmiot' })).toBeNull();
    await user.click(await within(open).findByRole('checkbox', { name: 'Całki' }));
    expect(await within(await doneRegion()).findByRole('checkbox', { name: 'Całki' })).toBeTruthy();
  });

  it('T29-V6: follows note and archive changes made elsewhere', async () => {
    const { services } = await renderApp(NOTES_HASH);
    const open = await openRegion();

    await act(async () => {
      await services.topics.add('id-1', 'Z innego miejsca');
    });
    expect(await within(open).findByText('Z innego miejsca')).toBeTruthy();

    await act(async () => {
      await services.subjects.archive('id-1');
    });
    await waitFor(() =>
      expect(within(open).queryByRole('textbox', { name: 'Nowe zagadnienie' })).toBeNull(),
    );
    expect(window.location.hash).toBe(NOTES_HASH);

    await act(async () => {
      await services.subjects.restore('id-1');
    });
    expect(await within(open).findByRole('textbox', { name: 'Nowe zagadnienie' })).toBeTruthy();
  });

  it('T29-V7: shows the 20 most recently mastered items and expands to all', async () => {
    const { user } = await renderApp(NOTES_HASH, async ({ repos }) => {
      for (let i = 1; i <= 21; i += 1) {
        await repos.topics.save({
          id: `top-${i}`,
          subjectId: 'id-1',
          text: `Temat ${i}`,
          createdAt: CLOCK - 1_000_000,
          doneAt: CLOCK - 1000 * i,
        });
      }
    });

    const done = await doneRegion();
    await waitFor(() => expect(within(done).getAllByRole('checkbox')).toHaveLength(20));
    expect(within(done).queryByText('Temat 21')).toBeNull();
    await user.click(within(done).getByRole('button', { name: 'Pokaż wszystkie (21)' }));
    expect(within(done).getAllByRole('checkbox')).toHaveLength(21);
  });

  it('T29-V8: leaves a running session untouched while notes change', async () => {
    const { repos, user } = await renderApp(NOTES_HASH, async ({ services }) => {
      await services.timer.start('id-1');
    });
    const before = await repos.sessions.getActive();
    expect(before).toBeDefined();
    expect(await screen.findByRole('complementary', { name: 'Trwająca sesja' })).toBeTruthy();

    const open = await openRegion();
    await user.type(within(open).getByRole('textbox', { name: 'Nowe zagadnienie' }), 'Granice');
    await user.click(within(open).getByRole('button', { name: 'Dodaj' }));
    await user.click(await within(open).findByRole('checkbox', { name: 'Granice' }));
    await within(await doneRegion()).findByRole('checkbox', { name: 'Granice' });

    expect(await repos.sessions.getActive()).toEqual(before);
    expect(await repos.sessions.listAll()).toHaveLength(1);
  });

  it('T29-V9: opens notes from the subject list in settings and closes the dialog', async () => {
    const { user } = await renderApp('');
    await user.click(await screen.findByRole('button', { name: 'Ustawienia' }));
    const dialog = await screen.findByRole('dialog', { name: 'Ustawienia' });
    await user.click(await within(dialog).findByRole('link', { name: 'Notatki: Fizyka' }));

    const heading = await screen.findByRole('heading', { name: 'Notatki: Fizyka' });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('T29-V10: falls back to home for an unknown subject', async () => {
    await renderApp('#/przedmiot/nieznany/notatki');
    expect(await screen.findByRole('region', { name: 'Sesja' })).toBeTruthy();
    expect(window.location.hash).toBe('#/');
  });
});
