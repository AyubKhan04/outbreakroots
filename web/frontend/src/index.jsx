import { createRoot } from 'react-dom/client';
import Site from './Site.jsx';

const roots = new WeakMap();

// Streamlit calls this on every run. The same React root is kept, so the page never flashes.
export default function mount({ parentElement, data, setTriggerValue }) {
  const host = parentElement.querySelector('#root');
  if (!host || !data) return undefined;
  if (!roots.has(host)) roots.set(host, createRoot(host));
  roots.get(host).render(
    <Site site={data.site} answer={data.answer} onSearch={request => setTriggerValue('search', request)} />
  );
  return () => {
    roots.get(host)?.unmount();
    roots.delete(host);
  };
}
