export interface Step {
  id: string;
  title: string;
  /** what was decided here, or why there is nothing to decide */
  answer?: string;
  /** nothing to decide: shown as done and passed over */
  skipped?: boolean;
  /** cannot be opened yet */
  locked?: boolean;
}

/** The numbered steps of a guided flow. One is open, the ones before it show their answer. */
export function Steps({ steps, current, onOpen }: { steps: Step[]; current: string; onOpen: (id: string) => void }) {
  const open = steps.findIndex(s => s.id === current);
  return (
    <ol className="steps">
      {steps.map((s, i) => (
        <li key={s.id} className={s.skipped || i < open ? 'done' : undefined}>
          <button type="button" aria-current={i === open ? 'step' : undefined}
            disabled={s.skipped || s.locked} onClick={() => onOpen(s.id)}>
            <span className="n">{i + 1}</span>
            <span>{s.title}{(s.skipped || i < open) && s.answer && <small>{s.answer}</small>}</span>
          </button>
        </li>
      ))}
    </ol>
  );
}

/** The step before or after one, passing over the skipped ones. */
export function neighbour(steps: Step[], current: string, by: 1 | -1) {
  let index = steps.findIndex(s => s.id === current) + by;
  while (steps[index]?.skipped) index += by;
  return steps[index]?.id;
}
