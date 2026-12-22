import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import FlowingMenu from './vendor/FlowingMenu.jsx';
import PartitionBar, { PartitionBarSegment } from './vendor/PartitionBar.jsx';
import Story from './Story.jsx';
import { MONTHS } from './layouts.js';

gsap.registerPlugin(ScrollTrigger);

const REPOSITORY = 'https://github.com/AyubKhan04/outbreakroots';
const IDSP = 'https://idsp.mohfw.gov.in/index4.php?lang=1&level=0&linkid=406&lid=3689';
const format = n => Number(n).toLocaleString('en-IN');
const percent = (n, total) => `${Math.round((100 * n) / total)}%`;
const plural = (n, word) => `${format(n)} ${word}${Number(n) === 1 ? '' : 's'}`;
const QUERIES = {
  School: 'students fell ill at a school', 'Religious event': 'ill after prasad at a temple',
  'Feast or function': 'ill after a village feast', Hostel: 'illness in a hostel', Wedding: 'ill after a wedding meal',
  College: 'students fell ill at a college', Funeral: 'ill after a funeral meal', Jail: 'inmates fell ill in a jail'
};
const EXAMPLES = ['ill after a wedding meal in Tamil Nadu', 'leaking water pipe', 'children ate wild seeds'];

function Events({ site, onPick }) {
  const items = useMemo(() => [...site.events].sort((a, b) => b.outbreaks - a.outbreaks).map(event => ({
    text: event.name,
    meta: plural(event.outbreaks, 'outbreak'),
    marquee: `${format(event.cases)} people ill, ${plural(event.deaths, 'death')}, most often ${event.disease}`
  })), [site]);
  return (
    <section className="events">
      <h2>Where people were</h2>
      <p className="lead">Places and events named in the comments. Choose one to read its reports.</p>
      <FlowingMenu
        items={items} align="left" intro={false} showArrow speed={90} ariaLabel="Search by event or place"
        bgColor="transparent" textColor="#10261E" marqueeBgColor="#C4316C" marqueeTextColor="#FFF6E0"
        borderColor="#10261E" onItemClick={item => onPick(QUERIES[item.text])}
      />
    </section>
  );
}

function Season({ site }) {
  return (
    <section className="season">
      <div>
        <h2>Each disease keeps its own calendar</h2>
        <p className="lead">
          Outbreaks that began in each month of {site.year}. The darkest cell in a row is that disease’s worst month.
        </p>
      </div>
      <table>
        <thead><tr><td />{MONTHS.map(m => <th key={m} scope="col"><span>{m[0]}</span><b>{m}</b></th>)}</tr></thead>
        <tbody>
          {site.season.map(row => {
            const most = Math.max(...row.months);
            return (
              <tr key={row.disease}>
                <th scope="row">{row.disease}</th>
                {row.months.map((n, m) => (
                  <td key={m} className={n / most > 0.62 ? 'deep' : ''} style={{ '--heat': `${Math.round((100 * n) / most)}%` }}
                    title={`${row.disease}, ${MONTHS[m]} ${site.year}: ${plural(n, 'outbreak')}`}>{n || ''}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

function Proof({ site }) {
  const { germ, sampled, none } = site.proof;
  const total = germ + sampled + none;
  const parts = [
    ['germ', germ, 'A germ was found', 'The comment names what patients tested positive for.'],
    ['sampled', sampled, 'Tested, no germ named', 'Samples were taken, but the result was negative, awaited or not given.'],
    ['none', none, 'No patient sample mentioned', 'The comment does not say that anyone was tested.']
  ];
  return (
    <section className="proof">
      <h2>Fewer than half name the germ</h2>
      <PartitionBar>
        {parts.map(([name, count, title, text]) => (
          <PartitionBarSegment key={name} num={count} className={`partition__segment--${name}`}>
            <strong>{percent(count, total)}</strong>
            <span>{title}</span>
            <small>{text}</small>
          </PartitionBarSegment>
        ))}
      </PartitionBar>
    </section>
  );
}

function date(text) {
  const [year, month, day] = text.split('-').map(Number);
  return year ? `${day} ${MONTHS[month - 1]} ${year}` : 'date not given';
}

function Search({ site, answer, onSearch, query, setQuery, busy }) {
  const [state, setState] = useState('');
  const shown = answer && !busy ? answer : null;
  const field = useRef(null);
  return (
    <section className="search" id="search">
      <h2>Has this happened before?</h2>
      <p className="lead">Describe it in plain words. The search looks for reports with the same meaning.</p>
      <form onSubmit={event => {
        event.preventDefault();
        if (query.trim()) onSearch(query, state);
        else field.current.focus();
      }}>
        <label className="search__words">
          <span>What happened</span>
          <input ref={field} value={query} onChange={e => setQuery(e.target.value)} maxLength={200} placeholder="ill after a wedding meal" autoComplete="off" />
        </label>
        <label className="search__state">
          <span>State</span>
          <select value={state} onChange={e => setState(e.target.value)}>
            <option value="">All India</option>
            {site.states.map(s => s.name).sort().map(name => <option key={name}>{name}</option>)}
          </select>
        </label>
        <button type="submit" disabled={busy}>{busy ? 'Searching' : 'Search'}</button>
      </form>
      <p className="search__try">
        Try{' '}
        {EXAMPLES.map(text => <button key={text} type="button" onClick={() => { setQuery(text); setState(''); onSearch(text, ''); }}>{text}</button>)}
      </p>
      <div aria-live="polite" className="search__answer">
        {busy && <p className="note">Searching. The first search can take a minute while the model loads.</p>}
        {shown?.error && <p className="note">{shown.error}</p>}
        {shown && !shown.error && !shown.results.length && <p className="note">Nothing found for {shown.state}. Try all India.</p>}
        {shown && shown.results.length > 0 && (
          <>
            <h3>Closest reports to “{shown.query}”{shown.state && !shown.query.includes(shown.state) ? ` in ${shown.state}` : ''}</h3>
            <ol>
              {shown.results.map(row => (
                <li key={`${row.outbreak_id}-${row.start_date}`}>
                  <div>
                    <h4>{row.disease}</h4>
                    <p>{row.district}, {row.state}</p>
                    <p>{date(row.start_date)}</p>
                  </div>
                  <blockquote>{row.sentence}</blockquote>
                  <div>
                    <p>{plural(row.cases || 0, 'case')}, {plural(row.deaths || 0, 'death')}</p>
                    <a href={row.source_url} target="_blank" rel="noreferrer">Open the report, page {row.source_page}</a>
                  </div>
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </section>
  );
}

function About({ site }) {
  const { totals, coverage } = site;
  return (
    <footer className="about" id="about">
      <div className="about__text">
        <h2>What this can’t tell you</h2>
        <p>
          This site holds {format(totals.outbreaks)} outbreaks from {format(totals.reports)} weekly reports, not every outbreak in India.
          Districts choose what to report, and many comments give no cause.
        </p>
        <p>This is a research project. It is not health guidance, and it is not affiliated with IDSP or the Government of India.</p>
      </div>
      <div className="coverage">
        <h3>Weeks collected so far</h3>
        {coverage.map(({ year, weeks }) => (
          <div className="coverage__row" key={year} role="img" aria-label={`${year}: ${plural(weeks.length, 'weekly report')}`}>
            <span>{year}</span>
            <div>{Array.from({ length: 52 }, (_, w) => <i key={w} className={weeks.includes(w + 1) ? 'on' : ''} />)}</div>
            <span>{weeks.length}</span>
          </div>
        ))}
      </div>
      <p className="about__source">
        Source: <a href={IDSP} target="_blank" rel="noreferrer">Integrated Disease Surveillance Programme</a>, Ministry of Health
        &amp; Family Welfare, Government of India. <a href={REPOSITORY} target="_blank" rel="noreferrer">Data and code on GitHub</a>.
      </p>
    </footer>
  );
}

export default function Site({ site, answer, onSearch }) {
  const root = useRef(null);
  const lenis = useRef(null);
  const [scroller, setScroller] = useState(null);
  const [query, setQuery] = useState('');
  const [waiting, setWaiting] = useState(null);
  const reduced = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, []);
  const busy = waiting !== null && answer?.id !== waiting;

  useLayoutEffect(() => {
    // Streamlit scrolls its own container, not the window.
    setScroller(root.current.closest('[data-testid="stMain"]') || document.scrollingElement);
  }, []);

  useEffect(() => {
    if (!scroller || reduced) return undefined;
    const smooth = new Lenis({ wrapper: scroller, content: root.current, lerp: 0.11 });
    const raf = time => smooth.raf(time * 1000);
    smooth.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(raf);
    gsap.ticker.lagSmoothing(0);
    lenis.current = smooth;
    return () => {
      gsap.ticker.remove(raf);
      smooth.destroy();
      lenis.current = null;
    };
  }, [scroller, reduced]);

  useEffect(() => {
    if (!scroller || reduced) return undefined;
    const context = gsap.context(() => {
      gsap.from('.partition__line', {
        scaleX: 0, transformOrigin: 'left', duration: 1.1, stagger: 0.18, ease: 'power3.inOut',
        scrollTrigger: { scroller, trigger: '.partition', start: 'top 80%', once: true }
      });
      gsap.from('.season tbody td', {
        opacity: 0, duration: 0.5, delay: index => (index % 12) * 0.07,
        scrollTrigger: { scroller, trigger: '.season table', start: 'top 75%', once: true }
      });
    }, root);
    return () => context.revert();
  }, [scroller, reduced, site]);

  // Results change the page height, so the scroll positions are measured again.
  useEffect(() => { ScrollTrigger.refresh(); }, [answer]);

  const go = target => event => {
    event?.preventDefault();
    const node = root.current.querySelector(target);
    if (lenis.current) lenis.current.scrollTo(node, { duration: 1.3 });
    else node.scrollIntoView();
  };
  const run = (text, state) => {
    if (!text.trim()) return;
    const id = `${Date.now()}`;
    setWaiting(id);
    onSearch({ query: text, state, id });
  };
  const pick = text => {
    setQuery(text);
    run(text, '');
    go('#search')();
  };

  return (
    <div className="obr" ref={root}>
      <nav className="bar" aria-label="Page">
        <a href="#top" onClick={go('#top')}>OutbreakRoots</a>
        <a href="#search" onClick={go('#search')}>Search</a>
        <a href="#about" onClick={go('#about')}>About the data</a>
      </nav>
      {scroller && <Story site={site} scroller={scroller} reduced={reduced} />}
      <main>
        <Events site={site} onPick={pick} />
        <Season site={site} />
        <Proof site={site} />
        <Search site={site} answer={answer} onSearch={run} query={query} setQuery={setQuery} busy={busy} />
      </main>
      <About site={site} />
    </div>
  );
}
