import type React from 'react';
import { useState } from 'react';
import type { SessionErrors, SessionInput } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { useSubjectList } from '../subjects/useSubjectList.ts';
import { SessionForm } from './SessionForm.tsx';

const HOUR_MS = 60 * 60 * 1000;
const SAVE_ERROR_MESSAGE = 'Nie udało się zapisać zmian. Spróbuj ponownie.';
const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać danych. Odśwież stronę.';

type AddSessionPanelProps = {
  defaultSubjectId?: string;
  open?: boolean;
  onAdded: () => void;
  onCancel: () => void;
};

export function AddSessionPanel({
  defaultSubjectId,
  open = true,
  onAdded,
  onCancel,
}: AddSessionPanelProps): React.JSX.Element {
  const { sessions: sessionService, now } = useAppServices();
  const { subjects, error: subjectsLoadError } = useSubjectList();

  const [formKey, setFormKey] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [appliedDefaultSubjectId, setAppliedDefaultSubjectId] = useState(defaultSubjectId);
  const [saveError, setSaveError] = useState<string | null>(null);

  if (!open && !dirty && defaultSubjectId !== appliedDefaultSubjectId) {
    setAppliedDefaultSubjectId(defaultSubjectId);
    setFormKey((current) => current + 1);
  }

  const activeSubjects = subjects.filter((item) => item.archivedAt === undefined);
  const initialSubjectId = defaultSubjectId ?? activeSubjects[0]?.id ?? '';

  async function handleAdd(input: SessionInput, confirmLong: boolean): Promise<SessionErrors> {
    try {
      const result = await sessionService.add(input, { confirmLong });
      if (!result.ok) {
        return result.errors;
      }
      setSaveError(null);
      setDirty(false);
      setAppliedDefaultSubjectId(defaultSubjectId);
      setFormKey((current) => current + 1);
      onAdded();
      return {};
    } catch {
      setSaveError(SAVE_ERROR_MESSAGE);
      return {};
    }
  }

  function handleCancel() {
    setDirty(false);
    setAppliedDefaultSubjectId(defaultSubjectId);
    setFormKey((current) => current + 1);
    setSaveError(null);
    onCancel();
  }

  const currentNow = now();

  return (
    <div className="add-session-panel" onChange={() => setDirty(true)}>
      {subjectsLoadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {saveError ? (
        <p className="app-alert" role="alert">
          {saveError}
        </p>
      ) : null}

      <SessionForm
        key={formKey}
        ariaLabel="Dodaj sesję ręcznie"
        initialValues={{
          subjectId: initialSubjectId,
          startedAt: currentNow - HOUR_MS,
          endedAt: currentNow,
        }}
        subjects={activeSubjects}
        onSubmit={handleAdd}
        onCancel={handleCancel}
      />
    </div>
  );
}
