import type React from 'react';
import { useEffect, useRef } from 'react';

const CLOSING_ATTRIBUTE = 'data-closing';

type DialogProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  labelledBy: string;
  initialFocus?: string;
  children: React.ReactNode;
};

function isOutsideRect(rect: DOMRect, clientX: number, clientY: number): boolean {
  return clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom;
}

// Closes the native dialog at once (focus is back, the page is usable);
// CSS keeps the inert element on screen until the exit transition ends.
function closeWithExit(dialog: HTMLDialogElement, isCurrent: () => boolean) {
  // Set before close(): its focus return flushes styles, and a frame of display: none
  // would drop the transition's starting point.
  dialog.setAttribute(CLOSING_ATTRIBUTE, '');
  dialog.close();
  dialog.inert = true;

  const animations = typeof dialog.getAnimations === 'function' ? dialog.getAnimations() : [];
  if (animations.length === 0) {
    endExit(dialog);
    return;
  }
  void Promise.allSettled(animations.map((animation) => animation.finished)).then(() => {
    if (isCurrent()) {
      endExit(dialog);
    }
  });
}

function endExit(dialog: HTMLDialogElement) {
  dialog.removeAttribute(CLOSING_ATTRIBUTE);
  dialog.inert = false;
}

export function Dialog({
  open,
  onClose,
  title,
  labelledBy,
  initialFocus,
  children,
}: DialogProps): React.JSX.Element {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const pointerDownOutsideRef = useRef(false);
  const shownRef = useRef(false);
  const exitIdRef = useRef(0);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }

    if (open) {
      shownRef.current = true;
      if (!dialog.open) {
        exitIdRef.current += 1;
        endExit(dialog);
        dialog.showModal();
        if (initialFocus) {
          dialog.querySelector<HTMLElement>(initialFocus)?.focus();
        }
      }
    } else if (shownRef.current) {
      shownRef.current = false;
      const exitId = ++exitIdRef.current;
      closeWithExit(dialog, () => exitIdRef.current === exitId);
    }
  }, [open, initialFocus]);

  function handleNativeClose() {
    // The close event is queued, so it can arrive after the dialog was opened again.
    if (open && !dialogRef.current?.open) {
      onClose();
    }
  }

  function handleCancel(event: React.SyntheticEvent<HTMLDialogElement>) {
    // A file input inside the dialog fires its own bubbling cancel event.
    if (event.target !== event.currentTarget) {
      return;
    }
    event.preventDefault();
    onClose();
  }

  function handlePointerDown(event: React.PointerEvent<HTMLDialogElement>) {
    const dialog = dialogRef.current;
    if (!dialog || !open || event.target !== dialog) {
      pointerDownOutsideRef.current = false;
      return;
    }
    const rect = dialog.getBoundingClientRect();
    pointerDownOutsideRef.current = isOutsideRect(rect, event.clientX, event.clientY);
  }

  function handlePointerUp(event: React.PointerEvent<HTMLDialogElement>) {
    const startedOutside = pointerDownOutsideRef.current;
    pointerDownOutsideRef.current = false;
    const dialog = dialogRef.current;
    if (!startedOutside || !dialog || !open || event.target !== dialog) {
      return;
    }
    const rect = dialog.getBoundingClientRect();
    if (isOutsideRect(rect, event.clientX, event.clientY)) {
      onClose();
    }
  }

  function handlePointerCancel() {
    pointerDownOutsideRef.current = false;
  }

  return (
    <>
      <dialog
        ref={dialogRef}
        className="app-dialog"
        aria-labelledby={labelledBy}
        onClose={handleNativeClose}
        onCancel={handleCancel}
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
      >
        <div className="app-dialog-bar">
          <h2 id={labelledBy} className="section-heading app-dialog-title">
            {title}
          </h2>
          <button
            className="btn btn-ghost app-dialog-close"
            type="button"
            aria-label="Zamknij"
            onClick={onClose}
          >
            ✕
          </button>
        </div>
        <div className="app-dialog-body">{children}</div>
      </dialog>
      <div className="app-dialog-scrim" aria-hidden="true" />
    </>
  );
}
