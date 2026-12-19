// What the page needs to behave in TouchDesigner's built-in browser: a dark theme like
// the rest of the program, and copy and paste, because that browser has no clipboard.

export const embedded = new URLSearchParams(location.search).get('in') === 'touchdesigner';

const prefersDark = matchMedia('(prefers-color-scheme: dark)');
const applyTheme = () => document.documentElement.classList.toggle('dark', embedded || prefersDark.matches);
applyTheme();
prefersDark.addEventListener('change', applyTheme);

type TextField = HTMLInputElement | HTMLTextAreaElement;
const focusedField = () => {
  const element = document.activeElement;
  return element instanceof HTMLTextAreaElement || (element instanceof HTMLInputElement && element.type === 'text')
    ? element as TextField : null;
};

/** Handle Ctrl+C, X and V through TouchDesigner. Returns a function that stops it. */
export function bridgeClipboard(send: (message: object) => boolean) {
  if (!embedded) return () => {};
  const onKeyDown = (e: KeyboardEvent) => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
    const key = e.key.toLowerCase();
    const field = focusedField();
    if (key === 'v' && field) {
      e.preventDefault();
      send({ type: 'paste' });
    } else if (key === 'c' || key === 'x') {
      const text = field
        ? field.value.slice(field.selectionStart ?? 0, field.selectionEnd ?? 0)
        : String(getSelection());
      if (!text) return;
      e.preventDefault();
      send({ type: 'copy', text });
      if (key === 'x' && field) document.execCommand('delete');
    } else if (key === 'a' && field) {
      e.preventDefault();
      field.select();
    }
  };
  document.addEventListener('keydown', onKeyDown);
  return () => document.removeEventListener('keydown', onKeyDown);
}

/** Put text from TouchDesigner's clipboard into the focused field as a normal paste. */
export function pasteText(text: string) {
  const field = focusedField();
  if (!field || !text) return;
  const data = new DataTransfer();
  data.setData('text', text);
  const event = new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true });
  if (field.dispatchEvent(event)) document.execCommand('insertText', false, text);
}
