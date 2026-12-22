// Where every dot sits in each scene of the story.

const GOLDEN = Math.PI * (3 - Math.sqrt(5));
export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// Column and row of each state on a tile map. Positions are approximate and show no borders.
const TILES = {
  'Jammu and Kashmir': [2, 0], Ladakh: [3, 0], Chandigarh: [1, 1], Punjab: [2, 1], 'Himachal Pradesh': [3, 1],
  Uttarakhand: [4, 1], Haryana: [2, 2], Delhi: [3, 2], 'Uttar Pradesh': [4, 2], Sikkim: [7, 2],
  'Arunachal Pradesh': [9, 2], Rajasthan: [2, 3], 'Madhya Pradesh': [3, 3], Bihar: [5, 3], 'West Bengal': [6, 3],
  Meghalaya: [7, 3], Assam: [8, 3], Nagaland: [9, 3], Gujarat: [1, 4], Chhattisgarh: [4, 4], Jharkhand: [5, 4],
  Tripura: [7, 4], Mizoram: [8, 4], Manipur: [9, 4], 'Dadra and Nagar Haveli and Daman and Diu': [1, 5],
  Maharashtra: [2, 5], Telangana: [4, 5], Odisha: [5, 5], Goa: [2, 6], Karnataka: [3, 6], 'Andhra Pradesh': [4, 6],
  Lakshadweep: [1, 7], Kerala: [3, 7], 'Tamil Nadu': [4, 7], Puducherry: [5, 7], 'Andaman and Nicobar Islands': [7, 7]
};
const SHORT = {
  'Jammu and Kashmir': 'J&K', 'Dadra and Nagar Haveli and Daman and Diu': 'DNH & DD',
  'Andaman and Nicobar Islands': 'Andaman', 'Himachal Pradesh': 'Himachal', 'Arunachal Pradesh': 'Arunachal',
  'Uttar Pradesh': 'Uttar Pr.', 'Madhya Pradesh': 'Madhya Pr.', 'Andhra Pradesh': 'Andhra'
};

const CODES = {
  'Jammu and Kashmir': 'JK', Ladakh: 'LA', Chandigarh: 'CH', Punjab: 'PB', 'Himachal Pradesh': 'HP', Uttarakhand: 'UK',
  Haryana: 'HR', Delhi: 'DL', 'Uttar Pradesh': 'UP', Sikkim: 'SK', 'Arunachal Pradesh': 'AR', Rajasthan: 'RJ',
  'Madhya Pradesh': 'MP', Bihar: 'BR', 'West Bengal': 'WB', Meghalaya: 'ML', Assam: 'AS', Nagaland: 'NL', Gujarat: 'GJ',
  Chhattisgarh: 'CG', Jharkhand: 'JH', Tripura: 'TR', Mizoram: 'MZ', Manipur: 'MN',
  'Dadra and Nagar Haveli and Daman and Diu': 'DN', Maharashtra: 'MH', Telangana: 'TG', Odisha: 'OD', Goa: 'GA',
  Karnataka: 'KA', 'Andhra Pradesh': 'AP', Lakshadweep: 'LD', Kerala: 'KL', 'Tamil Nadu': 'TN', Puducherry: 'PY',
  'Andaman and Nicobar Islands': 'AN'
};

export function random(seed) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const empty = count => ({ x: new Float32Array(count), y: new Float32Array(count), r: new Float32Array(count), labels: [], areas: [] });

function group(dots, column) {
  const groups = new Map();
  dots.forEach((dot, i) => {
    if (!groups.has(dot[column])) groups.set(dot[column], []);
    groups.get(dot[column]).push(i);
  });
  groups.forEach(list => list.sort((a, b) => dots[a][2] - dots[b][2]));
  return groups;
}

function cluster(scene, members, cx, cy, step, size) {
  members.forEach((i, n) => {
    const distance = step * Math.sqrt(n + 0.5);
    scene.x[i] = cx + Math.cos(n * GOLDEN) * distance;
    scene.y[i] = cy + Math.sin(n * GOLDEN) * distance;
    scene.r[i] = size;
  });
  return step * Math.sqrt(members.length);
}

const people = n => `${n.toLocaleString('en-IN')} ${n === 1 ? 'person' : 'people'} ill`;
const plural = (n, word) => `${n.toLocaleString('en-IN')} ${word}${n === 1 ? '' : 's'}`;
const describe = s => `${plural(s.outbreaks, 'outbreak')}, ${people(s.cases)}, ${plural(s.deaths, 'death')}. Most often ${s.disease}.`;

export function buildScenes(site, width, height) {
  const { dots } = site;
  const count = dots.length;
  const wide = width >= 900;
  const figure = wide
    ? { left: width * 0.38, right: width - 48, top: height * 0.14, bottom: height - 88 }
    : { left: 18, right: width - 18, top: height * 0.4, bottom: height - 84 };
  const fw = figure.right - figure.left;
  const fh = figure.bottom - figure.top;
  const rand = random(7);

  // 1. Spread out from one point, the way an outbreak does.
  const start = empty(count);
  const cx = wide ? width * 0.74 : width * 0.62;
  const cy = wide ? height * 0.56 : height * 0.8;
  const spread = wide ? Math.min(width, height * 1.7) * 0.15 : width * 0.21;
  for (let i = 0; i < count; i++) {
    const angle = rand() * Math.PI * 2;
    const distance = -Math.log(1 - rand() * 0.985) * spread * (0.75 + 0.5 * rand());
    start.x[i] = cx + Math.cos(angle) * distance * 1.1;
    start.y[i] = cy + Math.sin(angle) * distance * 0.85;
    // Keep the headline clear: the closer a dot is to it, the likelier it goes to the other side.
    const near = wide
      ? Math.min((width * 0.76 - start.x[i]) / (width * 0.14), (start.y[i] - height * 0.28) / (height * 0.1))
      : (height * 0.76 - start.y[i]) / (height * 0.12);
    if (rand() < near) {
      start.x[i] = 2 * cx - start.x[i];
      start.y[i] = 2 * cy - start.y[i];
    }
    start.r[i] = (wide ? 1.7 : 1.3) + rand() * rand() * (wide ? 3.4 : 2);
  }

  // 2. One column for each month.
  const months = empty(count);
  const byMonth = group(dots, 0);
  const slot = fw / 12;
  const columnWidth = slot * 0.74;
  const tallest = Math.max(...site.months);
  const step = Math.sqrt((columnWidth * (fh - 40)) / tallest) * 0.97;
  const across = Math.max(1, Math.floor(columnWidth / step));
  byMonth.forEach((members, month) => {
    members.forEach((i, n) => {
      if (month < 0) {
        months.x[i] = figure.left + rand() * fw;
        months.y[i] = height + 40;
        return;
      }
      months.x[i] = figure.left + slot * month + (slot - across * step) / 2 + ((n % across) + 0.5) * step;
      months.y[i] = figure.bottom - 26 - (Math.floor(n / across) + 0.5) * step;
      months.r[i] = step * 0.41;
    });
  });
  site.months.forEach((total, month) => {
    const x = figure.left + slot * (month + 0.5);
    const top = figure.bottom - 26 - Math.ceil(total / across) * step;
    months.labels.push({ x, y: figure.bottom - 4, text: wide ? MONTHS[month] : MONTHS[month][0], soft: true });
    if (total === tallest || month === 0) months.labels.push({ x, y: top - 9, text: String(total), bold: true });
    months.areas.push({ x: x - slot / 2, y: top - 20, w: slot, h: figure.bottom - top + 20, title: `${MONTHS[month]} ${site.year}`, body: `${plural(total, 'outbreak')} began.` });
  });

  // 3. A tile map of the states.
  const map = empty(count);
  const byState = group(dots, 1);
  const cell = Math.min(fw / 9.4, fh / 8.1);
  const mapLeft = figure.left + (fw - cell * 9) / 2 - cell * 0.5;
  const mapTop = figure.top + (fh - cell * 8) / 2;
  const largest = Math.max(...site.states.map(s => s.outbreaks));
  const mapStep = (cell * (cell > 52 ? 0.47 : 0.42)) / Math.sqrt(largest);
  Object.entries(TILES).forEach(([name, [column, row]]) => {
    const index = site.states.findIndex(s => s.name === name);
    const x = mapLeft + cell * (column - 0.5 + 0.5);
    const y = mapTop + cell * (row + 0.36);
    const state = site.states[index];
    if (state) cluster(map, byState.get(index), x, y, mapStep, Math.max(0.8, mapStep * 0.5));
    map.labels.push({ x, y: y + cell * 0.54 + (cell > 52 ? 0 : 5), text: cell > 52 ? SHORT[name] || name : CODES[name], soft: !state, halo: true, small: true });
    map.areas.push({ x: x - cell / 2, y: y - cell / 2, w: cell, h: cell, title: name, body: state ? describe(state) : 'No outbreak in the reports collected so far.' });
    if (!state) map.labels.push({ x, y: y + 4, text: '0', soft: true, small: true });
  });

  // 4. Events that the comments name. The rest settle at the bottom.
  const events = empty(count);
  const byEvent = group(dots, 3);
  const columns = 4;
  const eventCell = fw / columns;
  const rowHeight = Math.min(fh * 0.34, eventCell * 1.15);
  const most = Math.max(...site.events.map(e => e.outbreaks));
  const eventStep = Math.min(eventCell, rowHeight - 34) * 0.46 / Math.sqrt(most);
  [...site.events.keys()]
    .sort((a, b) => site.events[b].outbreaks - site.events[a].outbreaks)
    .forEach((index, place) => {
      const event = site.events[index];
      const x = figure.left + eventCell * ((place % columns) + 0.5);
      const y = figure.top + rowHeight * (Math.floor(place / columns) + 0.42);
      cluster(events, byEvent.get(index) || [], x, y, eventStep, eventStep * 0.48);
      const base = y + rowHeight * 0.5;
      events.labels.push({ x, y: base - 6, text: wide ? event.name : event.name.split(' ')[0], small: !wide }, { x, y: base + 11, text: String(event.outbreaks), soft: true, small: true });
      events.areas.push({ x: x - eventCell / 2, y: y - rowHeight / 2, w: eventCell, h: rowHeight, title: event.name, body: describe(event) });
    });
  const rest = byEvent.get(-1) || [];
  const top = figure.top + rowHeight * 2 + 34;
  const floor = Math.max(40, figure.bottom - top);
  const restStep = Math.sqrt((fw * floor) / rest.length);
  const perRow = Math.max(1, Math.floor(fw / restStep));
  rest.forEach((i, n) => {
    events.x[i] = figure.left + ((n % perRow) + 0.5) * (fw / perRow);
    events.y[i] = top + (Math.floor(n / perRow) + 0.5) * restStep;
    events.r[i] = Math.min(1.7, restStep * 0.26);
  });
  events.labels.push({ x: figure.left, y: figure.bottom + 22, text: `${rest.length.toLocaleString('en-IN')} comments name no event or place of this kind`, align: 'left', soft: true, small: true });

  return [start, months, map, events];
}
