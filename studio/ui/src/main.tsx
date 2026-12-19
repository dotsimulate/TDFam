import { createRoot } from 'react-dom/client';
import './index.css';
import { App } from './App';

// TouchDesigner's browser has no console, so errors are shown on the page
const errorBox = document.createElement('pre');
errorBox.className = 'js-error';
errorBox.hidden = true;
document.body.appendChild(errorBox);
const showError = (text: string) => {
  errorBox.hidden = false;
  const reload = document.createElement('button');
  reload.className = 'btn';
  reload.textContent = 'Reload';
  reload.onclick = () => location.reload();
  errorBox.replaceChildren(reload, '\n\n' + text);
};
window.addEventListener('error', e => showError(e.error?.stack ?? e.message));
window.addEventListener('unhandledrejection', e => showError(String(e.reason)));

createRoot(document.getElementById('root')!).render(<App />);
