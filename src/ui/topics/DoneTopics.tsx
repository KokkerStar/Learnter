import type React from 'react';
import { useEffect, useId, useRef, useState } from 'react';
import type { DoneTopic } from '../../domain/index.ts';
import { useAppServices } from '../appServices.ts';
import { formatDateKey } from '../format.ts';

const EMPTY_MESSAGE = 'Nie masz jeszcze opanowanych zagadnień.';
const LOAD_ERROR_MESSAGE = 'Nie udało się wczytać opanowanych zagadnień.';
const SAVE_ERROR_MESSAGE = 'Nie udało się przywrócić zagadnienia.';
const INITIAL_LIMIT = 20;

function topicKey(topic: DoneTopic): string {
  return topic.kind === 'session' ? `session-${topic.sessionId}` : `subject-${topic.topicId}`;
}

type DoneTopicsProps = {
  subjectId: string;
};

export function DoneTopics({ subjectId }: DoneTopicsProps): React.JSX.Element {
  const { topics } = useAppServices();
  const headingId = useId();
  const headingRef = useRef<HTMLHeadingElement>(null);

  const [items, setItems] = useState<DoneTopic[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [pendingKey, setPendingKey] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let requestSeq = 0;

    function load() {
      const seq = ++requestSeq;
      void topics
        .listDone(subjectId)
        .then((nextItems) => {
          if (!cancelled && seq === requestSeq) {
            setItems(nextItems);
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
    const unsubscribe = topics.subscribe(load);

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [subjectId, topics]);

  async function handleReopen(topic: DoneTopic) {
    if (pendingKey !== null) {
      return;
    }
    setPendingKey(topicKey(topic));
    setSaveError(false);
    try {
      if (topic.kind === 'session') {
        await topics.setDone(topic.sessionId, false);
      } else {
        await topics.setTopicDone(topic.topicId, false);
      }
      // The focused checkbox leaves this list, so keep keyboard focus in the section.
      headingRef.current?.focus();
    } catch {
      setSaveError(true);
    } finally {
      setPendingKey(null);
    }
  }

  const visibleItems = items === null || showAll ? items : items.slice(0, INITIAL_LIMIT);

  return (
    <section className="topics-section" aria-labelledby={headingId}>
      <h3 className="topics-heading" id={headingId} ref={headingRef} tabIndex={-1}>
        {items !== null && items.length > 0 ? `Opanowane (${items.length})` : 'Opanowane'}
      </h3>

      {loadError ? (
        <p className="app-alert" role="alert">
          {LOAD_ERROR_MESSAGE}
        </p>
      ) : null}

      {saveError ? (
        <p className="app-alert" role="alert">
          {SAVE_ERROR_MESSAGE}
        </p>
      ) : null}

      {items !== null && visibleItems !== null && !loadError ? (
        items.length === 0 ? (
          <p className="topics-empty">{EMPTY_MESSAGE}</p>
        ) : (
          <>
            <ul className="topics-list" aria-label="Zagadnienia opanowane">
              {visibleItems.map((topic) => {
                const key = topicKey(topic);
                return (
                  <li className="topics-item" key={key}>
                    <div className="topics-row">
                      <label className="topics-label">
                        <input
                          className="topics-checkbox"
                          type="checkbox"
                          checked={pendingKey !== key}
                          disabled={pendingKey !== null}
                          onChange={() => void handleReopen(topic)}
                        />
                        <span className="topics-note topics-note-done">{topic.note}</span>
                      </label>
                      <div className="topics-meta">
                        <span className="topics-date">
                          opanowane {formatDateKey(topic.doneDate)}
                        </span>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
            {visibleItems.length < items.length ? (
              <button
                className="btn btn-ghost topics-show-all"
                type="button"
                onClick={() => setShowAll(true)}
              >
                {`Pokaż wszystkie (${items.length})`}
              </button>
            ) : null}
          </>
        )
      ) : null}
    </section>
  );
}
