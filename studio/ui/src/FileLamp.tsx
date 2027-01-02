import type { FileStatus } from './studio';

/** The lamp compares authoring files with the last published release or first observation. */
export function FileLamp({ status, detail = false }: { status?: FileStatus; detail?: boolean }) {
  if (!status) return null;
  const { state, text } = status;
  const warn = state === 'changed' || state === 'error';
  return (
    <span className={state === 'error' ? 'error' : warn ? 'warning' : 'dim'} title={text}>
      <span className="file-lamp" role="img" aria-label={text}>
        {warn ? '⚠' : state === 'same' ? '●' : '○'}
      </span>
      {detail && text}
    </span>
  );
}
