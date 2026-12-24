// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Dialog } from './Dialog.tsx';

afterEach(() => {
  cleanup();
  Reflect.deleteProperty(HTMLDialogElement.prototype, 'getAnimations');
});

// jsdom has no getAnimations; each call stands for one running exit transition.
function stubExitAnimation() {
  const finishers: Array<() => void> = [];
  Object.defineProperty(HTMLDialogElement.prototype, 'getAnimations', {
    configurable: true,
    value: () => [
      {
        finished: new Promise<void>((resolve) => {
          finishers.push(resolve);
        }),
      },
    ],
  });
  return {
    finish(index = finishers.length - 1) {
      finishers[index]?.();
    },
  };
}

function TestDialogHost({
  initialOpen = false,
  initialFocus,
  onCloseSpy,
}: {
  initialOpen?: boolean;
  initialFocus?: string;
  onCloseSpy?: () => void;
}) {
  const [open, setOpen] = useState(initialOpen);

  function handleClose() {
    onCloseSpy?.();
    setOpen(false);
  }

  return (
    <div>
      <button type="button" onClick={() => setOpen(true)}>
        Otwórz
      </button>
      <Dialog
        open={open}
        onClose={handleClose}
        title="Okno"
        labelledBy="test-dialog-title"
        initialFocus={initialFocus}
      >
        <label htmlFor="test-dialog-input">Pole</label>
        <input id="test-dialog-input" type="text" />
      </Dialog>
    </div>
  );
}

describe('Dialog', () => {
  it('T20-D1: toggles dialog.open between false, true, and false and exposes dialog role when open', async () => {
    const user = userEvent.setup();
    const { container } = render(<TestDialogHost />);

    const dialog = container.querySelector('dialog');
    expect(dialog).not.toBeNull();
    expect(dialog?.open).toBe(false);
    expect(screen.queryByRole('dialog', { name: 'Okno' })).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Otwórz' }));

    expect(dialog?.open).toBe(true);
    expect(screen.getByRole('dialog', { name: 'Okno' })).toBe(dialog);

    await user.click(screen.getByRole('button', { name: 'Zamknij' }));

    expect(dialog?.open).toBe(false);
    expect(screen.queryByRole('dialog', { name: 'Okno' })).toBeNull();
  });

  it('T20-D2: invokes onClose once on native dialog.close() when open', () => {
    const onClose = vi.fn();
    render(<TestDialogHost initialOpen onCloseSpy={onClose} />);

    const dialog = screen.getByRole('dialog', { name: 'Okno' }) as HTMLDialogElement;
    expect(dialog.open).toBe(true);

    act(() => {
      dialog.close();
    });

    expect(onClose).toHaveBeenCalledTimes(1);
    expect(dialog.open).toBe(false);
  });

  it('T20-D3: invokes onClose once when pointerdown and pointerup occur outside dialog rect', () => {
    const onClose = vi.fn();
    render(<TestDialogHost initialOpen onCloseSpy={onClose} />);

    const dialog = screen.getByRole('dialog', { name: 'Okno' }) as HTMLDialogElement;
    vi.spyOn(dialog, 'getBoundingClientRect').mockReturnValue(new DOMRect(10, 10, 100, 100));

    fireEvent.pointerDown(dialog, { clientX: 1, clientY: 1 });
    fireEvent.pointerUp(dialog, { clientX: 1, clientY: 1 });

    expect(onClose).toHaveBeenCalledTimes(1);
    expect(dialog.open).toBe(false);
  });

  it('T20-D4: does not close when pointer goes down inside and up outside', () => {
    const onClose = vi.fn();
    render(<TestDialogHost initialOpen onCloseSpy={onClose} />);

    const dialog = screen.getByRole('dialog', { name: 'Okno' }) as HTMLDialogElement;
    vi.spyOn(dialog, 'getBoundingClientRect').mockReturnValue(new DOMRect(10, 10, 100, 100));

    fireEvent.pointerDown(dialog, { clientX: 50, clientY: 50 });
    fireEvent.pointerUp(dialog, { clientX: 1, clientY: 1 });

    expect(onClose).not.toHaveBeenCalled();
    expect(dialog.open).toBe(true);
  });

  it('T20-D5: invokes onClose once when clicking the close button', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<TestDialogHost initialOpen onCloseSpy={onClose} />);

    await user.click(screen.getByRole('button', { name: 'Zamknij' }));

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('T20-D6: focuses the element matching initialFocus when opened', async () => {
    const user = userEvent.setup();
    render(<TestDialogHost initialFocus="input" />);

    await user.click(screen.getByRole('button', { name: 'Otwórz' }));

    const input = screen.getByLabelText('Pole');
    expect(document.activeElement).toBe(input);
  });

  it('T30-D1: shows the title as a level 2 heading that names the dialog', () => {
    render(<TestDialogHost initialOpen />);

    const dialog = screen.getByRole('dialog', { name: 'Okno' });
    const heading = within(dialog).getByRole('heading', { level: 2, name: 'Okno' });
    expect(heading.id).toBe('test-dialog-title');
  });

  it('T30-D2: closes natively at once and stays visible and inert until the exit ends', async () => {
    const exit = stubExitAnimation();
    const user = userEvent.setup();
    const { container } = render(<TestDialogHost />);
    const opener = screen.getByRole('button', { name: 'Otwórz' });
    const dialog = container.querySelector('dialog') as HTMLDialogElement;

    await user.click(opener);
    await user.click(screen.getByRole('button', { name: 'Zamknij' }));

    expect(dialog.open).toBe(false);
    expect(document.activeElement).toBe(opener);
    expect(dialog.hasAttribute('data-closing')).toBe(true);
    expect(dialog.inert).toBe(true);

    await act(async () => exit.finish());

    expect(dialog.hasAttribute('data-closing')).toBe(false);
    expect(dialog.inert).toBe(false);
  });

  it('T30-D3: reopening during the exit cancels it and the old exit changes nothing', async () => {
    const exit = stubExitAnimation();
    const user = userEvent.setup();
    const { container } = render(<TestDialogHost />);
    const opener = screen.getByRole('button', { name: 'Otwórz' });
    const dialog = container.querySelector('dialog') as HTMLDialogElement;

    await user.click(opener);
    await user.click(screen.getByRole('button', { name: 'Zamknij' }));
    await user.click(opener);

    expect(dialog.open).toBe(true);
    expect(dialog.hasAttribute('data-closing')).toBe(false);
    expect(dialog.inert).toBe(false);

    await user.click(screen.getByRole('button', { name: 'Zamknij' }));
    await act(async () => exit.finish(0));

    expect(dialog.hasAttribute('data-closing')).toBe(true);
  });

  it('T30-D4: cancel on the dialog closes it once; cancel from a child does not', () => {
    const onClose = vi.fn();
    render(<TestDialogHost initialOpen onCloseSpy={onClose} />);
    const dialog = screen.getByRole('dialog', { name: 'Okno' }) as HTMLDialogElement;

    fireEvent(screen.getByLabelText('Pole'), new Event('cancel', { bubbles: true }));
    expect(onClose).not.toHaveBeenCalled();
    expect(dialog.open).toBe(true);

    fireEvent(dialog, new Event('cancel', { cancelable: true }));
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(dialog.open).toBe(false);
  });
});
