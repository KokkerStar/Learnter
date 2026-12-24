import type React from 'react';
import { useId, useState, type FormEvent } from 'react';
import { TOPIC_TEXT_MAX, type Subject } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { Dialog } from '../common/Dialog.tsx';

const TEXT_EMPTY_MESSAGE = 'Wpisz treść notatki.';
const TEXT_TOO_LONG_MESSAGE = 'Notatka może mieć najwyżej 200 znaków.';
const SAVE_ERROR_MESSAGE = 'Nie udało się zapisać notatki.';
const HELPER_TEXT = 'Trafi do „Do powtórki” w widoku przedmiotu.';

type QuickTopicDialogProps = {
  open: boolean;
  subjects: Subject[];
  defaultSubjectId: string | null;
  onClose: () => void;
  onSaved: (subject: Subject) => void;
};

export function QuickTopicDialog({
  open,
  subjects,
  defaultSubjectId,
  onClose,
  onSaved,
}: QuickTopicDialogProps): React.JSX.Element {
  const { topics } = useAppServices();
  const headingId = useId();
  const textareaId = useId();
  const hintId = useId();
  const errorId = useId();

  const [optionsMounted, setOptionsMounted] = useState(open);
  const [prevOpen, setPrevOpen] = useState(open);
  const [selectedId, setSelectedId] = useState<string | null>(defaultSubjectId);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState(false);

  if (open !== prevOpen) {
    setPrevOpen(open);
    if (open) {
      setOptionsMounted(true);
      setSelectedId(defaultSubjectId);
      setFieldError(null);
      setSaveError(false);
    }
  }

  const selectedSubject = subjects.find((item) => item.id === selectedId);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !selectedSubject) {
      return;
    }

    setBusy(true);
    setFieldError(null);
    setSaveError(false);
    try {
      const result = await topics.add(selectedSubject.id, text);
      if (result.ok) {
        setText('');
        setFieldError(null);
        setSaveError(false);
        onSaved(selectedSubject);
        onClose();
      } else if (result.error === 'textEmpty') {
        setFieldError(TEXT_EMPTY_MESSAGE);
      } else if (result.error === 'textTooLong') {
        setFieldError(TEXT_TOO_LONG_MESSAGE);
      } else {
        setSaveError(true);
      }
    } catch {
      setSaveError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open={open}
      title="Nowa notatka"
      labelledBy={headingId}
      initialFocus="textarea"
      onClose={onClose}
    >
      <form
        className="start-session-panel"
        onSubmit={(event) => {
          void handleSubmit(event);
        }}
        noValidate
      >
        {saveError ? (
          <p className="app-alert" role="alert">
            {SAVE_ERROR_MESSAGE}
          </p>
        ) : null}

        {optionsMounted ? (
          <fieldset className="start-session-fieldset" disabled={busy}>
            <legend className="start-session-legend">Przedmiot</legend>
            <div className="start-session-options">
              {subjects.map((subject) => (
                <label className="start-session-option" key={subject.id}>
                  <input
                    type="radio"
                    name="quick-topic-subject"
                    value={subject.id}
                    checked={selectedId === subject.id}
                    onChange={() => {
                      setSelectedId(subject.id);
                      if (saveError) {
                        setSaveError(false);
                      }
                    }}
                  />
                  <span
                    className="subject-color-dot"
                    aria-hidden="true"
                    style={{ backgroundColor: subject.color }}
                  />
                  <span className="start-session-option-name">{subject.name}</span>
                </label>
              ))}
            </div>
          </fieldset>
        ) : null}

        <div className="form-field">
          <label className="form-label" htmlFor={textareaId}>
            Treść
          </label>
          <textarea
            id={textareaId}
            className="form-input quick-topic-textarea"
            rows={3}
            maxLength={TOPIC_TEXT_MAX}
            value={text}
            disabled={busy}
            onChange={(event) => {
              setText(event.target.value);
              if (fieldError !== null) {
                setFieldError(null);
              }
              if (saveError) {
                setSaveError(false);
              }
            }}
            aria-invalid={Boolean(fieldError)}
            aria-describedby={fieldError ? `${errorId} ${hintId}` : hintId}
          />
          <p className="quick-topic-hint" id={hintId}>
            {HELPER_TEXT}
          </p>
          {fieldError ? (
            <p className="field-error" id={errorId} role="alert">
              {fieldError}
            </p>
          ) : null}
        </div>

        <div className="start-session-actions">
          <button className="btn btn-primary" type="submit" disabled={busy || !selectedSubject}>
            Zapisz
          </button>
          <button className="btn btn-ghost" type="button" disabled={busy} onClick={onClose}>
            Anuluj
          </button>
        </div>
      </form>
    </Dialog>
  );
}
