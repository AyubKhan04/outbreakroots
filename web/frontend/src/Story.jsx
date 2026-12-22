import { useEffect, useRef, useState } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import SplitText from './vendor/SplitText.jsx';
import { buildScenes, random } from './layouts.js';

const INK = [16, 38, 30];
const YELLOW = [245, 183, 0];
export const FAMILY_COLOURS = ['#C79200', '#E0508A', '#2E9FB8', '#7F9188'];
const RGB = FAMILY_COLOURS.map(hex => [1, 3, 5].map(at => parseInt(hex.slice(at, at + 2), 16)));
// Scroll positions (0 to 1) where the dots move from one scene to the next.
const MOVES = [[0.05, 0.24], [0.41, 0.54], [0.71, 0.84]];
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
const css = rgb => `rgb(${rgb.join(',')})`;
const clamp = v => Math.min(1, Math.max(0, v));
const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const format = n => n.toLocaleString('en-IN');

export default function Story({ site, scroller, reduced }) {
  const section = useRef(null);
  const stage = useRef(null);
  const canvas = useRef(null);
  const [tip, setTip] = useState(null);

  useEffect(() => {
    const context = canvas.current.getContext('2d');
    const { dots } = site;
    const rand = random(11);
    const late = Float32Array.from(dots, () => rand());
    const groups = [0, 1, 2, 3].flatMap(family => [true, false].map(named => ({
      family, named, members: dots.flatMap((dot, i) => (dot[2] === family && dot[3] >= 0 === named ? [i] : []))
    })));
    let scenes = [];
    let width = 0;
    let height = 0;
    let progress = 0;
    let entrance = reduced ? 1 : 0;
    let visible = true;

    const draw = time => {
      const moves = MOVES.map(([from, to]) => clamp((progress - from) / (to - from)));
      const active = moves.findLastIndex(m => m > 0);
      const from = scenes[Math.max(0, active)];
      const to = scenes[active + 1] || from;
      const t = active < 0 ? 0 : moves[active];
      const dark = clamp(moves[0] * 1.6);
      const paper = mix(YELLOW, INK, dark);
      stage.current.style.setProperty('--paper', css(paper));
      context.fillStyle = css(paper);
      context.fillRect(0, 0, width, height);
      const drift = reduced ? 0 : (1 - moves[0]) * 3;
      for (const { family, named, members } of groups) {
        context.fillStyle = css(mix(INK, RGB[family], dark));
        context.globalAlpha = named ? 1 : 1 - moves[2] * 0.5;
        context.beginPath();
        for (const i of members) {
          const local = ease(clamp(t * 1.5 - late[i] * 0.5));
          const grown = entrance >= 1 ? 1 : ease(clamp(entrance * 2 - late[i]));
          const a = active < 0 ? scenes[0] : from;
          const b = active < 0 ? scenes[0] : to;
          let x = a.x[i] + (b.x[i] - a.x[i]) * local;
          let y = a.y[i] + (b.y[i] - a.y[i]) * local;
          const r = (a.r[i] + (b.r[i] - a.r[i]) * local) * grown;
          if (r < 0.15) continue;
          if (grown < 1) {
            x = scenes[0].cx + (x - scenes[0].cx) * grown;
            y = scenes[0].cy + (y - scenes[0].cy) * grown;
          }
          if (drift) {
            x += Math.sin(time / 1700 + late[i] * 40) * drift;
            y += Math.cos(time / 2100 + late[i] * 60) * drift;
          }
          context.moveTo(x + r, y);
          context.arc(x, y, r, 0, Math.PI * 2);
        }
        context.fill();
      }
      context.globalAlpha = 1;
      scenes.slice(1).forEach((scene, n) => {
        const shown = clamp((moves[n] - 0.75) * 4) * (1 - clamp((moves[n + 1] || 0) * 5));
        if (!shown) return;
        context.globalAlpha = shown;
        for (const label of scene.labels) {
          context.font = `${label.bold ? 700 : 500} ${label.small ? 12 : 14}px Archivo, sans-serif`;
          context.textAlign = label.align || 'center';
          if (label.halo) {
            context.strokeStyle = css(paper);
            context.lineWidth = 4;
            context.lineJoin = 'round';
            context.strokeText(label.text, label.x, label.y);
          }
          context.fillStyle = label.soft ? '#A9B8AF' : '#F3F6F0';
          context.fillText(label.text, label.x, label.y);
        }
      });
      context.globalAlpha = 1;
    };

    const resize = () => {
      const box = stage.current.getBoundingClientRect();
      if (!box.width || !box.height) return;
      width = box.width;
      height = box.height;
      const density = Math.min(2, window.devicePixelRatio || 1);
      canvas.current.width = Math.round(width * density);
      canvas.current.height = Math.round(height * density);
      context.setTransform(density, 0, 0, density, 0, 0);
      scenes = buildScenes(site, width, height);
      scenes[0].cx = scenes[0].x.reduce((a, b) => a + b, 0) / dots.length;
      scenes[0].cy = scenes[0].y.reduce((a, b) => a + b, 0) / dots.length;
      draw(performance.now());
      ScrollTrigger.refresh();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(stage.current);
    document.fonts?.ready.then(resize);

    const tick = () => {
      if (visible && scenes.length && progress < MOVES[0][1] && !reduced) draw(performance.now());
    };
    gsap.ticker.add(tick);
    const opening = gsap.to({ v: 0 }, {
      v: 1, duration: reduced ? 0.01 : 2.4, delay: 0.15, ease: 'power2.out',
      onUpdate() { entrance = this.targets()[0].v; }
    });

    const captions = stage.current.querySelectorAll('.caption');
    const hero = stage.current.querySelector('.hero');
    const legend = stage.current.querySelector('.legend');
    const trigger = ScrollTrigger.create({
      scroller, trigger: section.current, start: 'top top', end: 'bottom bottom',
      onToggle: self => { visible = self.isActive || self.progress === 0; },
      onUpdate: self => {
        progress = self.progress;
        setTip(null);
        const away = clamp((progress - 0.02) * 12);
        gsap.set(hero, { autoAlpha: 1 - away, y: -60 * away });
        gsap.set(legend, { autoAlpha: clamp((progress - 0.2) * 20) });
        captions.forEach((caption, n) => {
          const enter = clamp((progress - MOVES[n][1] + 0.07) * 16);
          const leave = MOVES[n + 1] ? clamp((progress - MOVES[n + 1][0] + 0.01) * 20) : 0;
          gsap.set(caption, { autoAlpha: enter * (1 - leave), y: 34 * (1 - enter) - 34 * leave });
        });
        if (scenes.length) draw(performance.now());
      }
    });

    const point = event => {
      const settled = MOVES.findLastIndex(([, to]) => progress >= to);
      const next = MOVES[settled + 1];
      if (settled < 0 || (next && progress > next[0])) return setTip(null);
      const box = stage.current.getBoundingClientRect();
      const x = event.clientX - box.left;
      const y = event.clientY - box.top;
      const area = scenes[settled + 1].areas.find(a => x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h);
      return setTip(area ? { ...area, left: Math.min(Math.max(x, 130), width - 130), top: y, below: y < 150 } : null);
    };
    const leave = () => setTip(null);
    const node = stage.current;
    node.addEventListener('pointermove', point);
    node.addEventListener('pointerdown', point);
    node.addEventListener('pointerleave', leave);
    return () => {
      node.removeEventListener('pointermove', point);
      node.removeEventListener('pointerdown', point);
      node.removeEventListener('pointerleave', leave);
      gsap.ticker.remove(tick);
      opening.kill();
      trigger.kill();
      observer.disconnect();
    };
  }, [site, scroller, reduced]);

  const { totals, months, states } = site;
  const peak = months.indexOf(Math.max(...months));
  const long = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  return (
    <section className="story" ref={section} id="top">
      <div className="stage" ref={stage}>
        <canvas ref={canvas} aria-hidden="true" />
        <div className="hero">
          <SplitText
            tag="h1" text={`What was happening when ${format(totals.cases)} people fell ill?`} trigger="load" splitType="words"
            from={{ yPercent: 110 }} to={{ yPercent: 0 }} mask duration={0.9} delay={45} ease="power4.out" textAlign="left"
          />
          <p>
            Every week, India’s districts report their disease outbreaks and add a few sentences on each one.
            Here are {format(totals.outbreaks)} of them. Each dot is one outbreak.
          </p>
        </div>
        <div className="caption">
          <h2>They climb with the rains.</h2>
          <p>
            {format(months[peak])} outbreaks began in {long[peak]} {site.year}, against {format(months[0])} in January.
            One January report is still missing, so that month is a little low.
          </p>
        </div>
        <div className="caption">
          <h2>{states[0].name} reports the most.</h2>
          <p>
            {format(states[0].outbreaks)} outbreaks here, then {states[1].name} with {format(states[1].outbreaks)}.
            A high count can mean closer watching as much as more illness.
          </p>
        </div>
        <div className="caption">
          <h2>{format(totals.named_event)} began somewhere we can name.</h2>
          <p>
            A school, a temple, a wedding meal. These come from words in the comments, not from an official
            category, so read them as a minimum.
          </p>
        </div>
        <ul className="legend" aria-label="Colours">
          {site.families.map((name, i) => <li key={name}><i style={{ background: FAMILY_COLOURS[i] }} />{name}</li>)}
        </ul>
        {tip && (
          <div className={`tip ${tip.below ? 'tip--below' : ''}`} style={{ left: tip.left, top: tip.top }} role="status">
            <strong>{tip.title}</strong>{tip.body}
          </div>
        )}
      </div>
    </section>
  );
}
