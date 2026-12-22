// Partition Bar by 8StarLabs, from 21st.dev, see 8STARLABS-LICENSE.md.
// Changed: plain CSS classes in place of Tailwind, and only the options used here.
import { Children, createContext, isValidElement, useContext } from 'react';

const Total = createContext(0);

export default function PartitionBar({ children, className = '' }) {
  const total = Children.toArray(children).reduce(
    (sum, child) => (isValidElement(child) ? sum + (child.props.num || 0) : sum),
    0
  );
  return (
    <Total.Provider value={total}>
      <ul className={`partition ${className}`}>{children}</ul>
    </Total.Provider>
  );
}

export function PartitionBarSegment({ children, num = 0, className = '' }) {
  const total = useContext(Total);
  return (
    <li className={`partition__segment ${className}`} style={{ '--share': total ? num / total : 0 }}>
      <div className="partition__line" />
      <div className="partition__text">{children}</div>
    </li>
  );
}
