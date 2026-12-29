// The calculations. No page code here, so every rule can be tested on its own (see test.js).
var Tools = (function () {
  const DAY = 86400000;
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const num = d => Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) / DAY;   // date text -> day number
  const text = n => new Date(n * DAY).toISOString().slice(0, 10);
  const weekday = d => days[(new Date(num(d) * DAY).getUTCDay() + 6) % 7];
  const yes = v => /^(y|yes|true|1)$/i.test(v || "");
  const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const group = (rows, key) => rows.reduce((m, r) => { const k = key(r); (m[k] = m[k] || []).push(r); return m; }, {});

  // The sample school's rules, based on one real school's published policy.
  const RULES = { trialHoldHours: 48, makeupsPerYear: 2, noticeDays: 30, noticeBy: 7 };
  // Warning signs and their weights. These are starting guesses: the look-back test shows whether they work on real records.
  const SIGNS = [
    { key: "away", points: 3, label: "Hasn't come for 3 weeks" },
    { key: "missing", points: 2, label: "Missed 2 or more of the last 4 lessons" },
    { key: "owed", points: 1, label: "Has 2 or more missed lessons not made up" },
    { key: "new", points: 1, label: "Started less than 4 months ago" }];
  const WARN = 3;

  function parseCSV(input) {
    const rows = []; let row = [], cell = "", quoted = false;
    const s = input.replace(/^\uFEFF/, "");
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (quoted) { if (c === '"') { if (s[i + 1] === '"') { cell += '"'; i++; } else quoted = false; } else cell += c; }
      else if (c === '"') quoted = true;
      else if (c === ",") { row.push(cell); cell = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && s[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
      else cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    const head = (rows.shift() || []).map(h => h.trim().toLowerCase());
    return rows.filter(r => r.some(v => v.trim())).map(r => Object.fromEntries(head.map((h, i) => [h, (r[i] || "").trim()])));
  }

  // 1. Keep students
  function signs(student, lessons, today) {
    if (student.started && num(student.started) > today) return null;
    const past = lessons.filter(l => num(l.date) <= today && l.status !== "school closed").sort((a, b) => num(b.date) - num(a.date));
    if (!past.length) return null;
    const missed = l => l.status !== "attended", last = past.find(l => !missed(l));
    const found = {
      away: today - (last ? num(last.date) : num(student.started)) > 21 && today - num(past[0].date) <= 21,
      missing: past.slice(0, 4).filter(missed).length >= 2,
      owed: past.filter(l => missed(l) && !yes(l.made_up) && today - num(l.date) <= 90).length >= 2,
      new: today - num(student.started) < 120 };
    const hit = SIGNS.filter(s => found[s.key]);
    return { points: hit.reduce((a, s) => a + s.points, 0), why: hit.map(s => s.label), last: last ? last.date : null };
  }
  const active = (s, today) => num(s.started) <= today && (!s.ended || num(s.ended) > today);
  function atRisk(students, lessons, today) {
    const by = group(lessons, l => l.student);
    return students.filter(s => active(s, today)).map(s => ({ ...s, ...signs(s, by[s.id] || [], today) }))
      .filter(s => s.points >= WARN).sort((a, b) => b.points - a.points || b.monthly_fee - a.monthly_fee);
  }
  // Pretend it is an earlier month, use only what was known then, and see who left in the next 60 days.
  function lookBack(students, lessons, today, horizon = 60) {
    const by = group(lessons, l => l.student), first = Math.min(...lessons.map(l => num(l.date))) + 60;
    const t = { flagged: 0, flaggedLeft: 0, quiet: 0, quietLeft: 0 };
    for (let d = first; d <= today - horizon; d += 30)
      for (const s of students) {
        if (!active(s, d)) continue;
        const r = signs(s, by[s.id] || [], d); if (!r) continue;
        const left = s.ended && num(s.ended) <= d + horizon, f = r.points >= WARN;
        t[f ? "flagged" : "quiet"]++; if (left) t[f ? "flaggedLeft" : "quietLeft"]++;
      }
    t.rateFlagged = t.flagged ? 100 * t.flaggedLeft / t.flagged : 0;
    t.rateQuiet = t.quiet ? 100 * t.quietLeft / t.quiet : 0;
    t.caught = t.flaggedLeft + t.quietLeft ? 100 * t.flaggedLeft / (t.flaggedLeft + t.quietLeft) : 0;
    return t;
  }
  // Kaplan-Meier: share still enrolled after n months, counting current students fairly for the time they have been here.
  function stay(students, today, months = [3, 6, 12]) {
    const spans = students.filter(s => num(s.started) <= today).map(s => {
      const left = s.ended && num(s.ended) <= today; return { t: (left ? num(s.ended) : today) - num(s.started), left }; });
    return months.map(m => {
      let share = 1;
      for (const t of [...new Set(spans.filter(s => s.left && s.t <= m * 30.4).map(s => s.t))].sort((a, b) => a - b))
        share *= 1 - spans.filter(s => s.left && s.t === t).length / spans.filter(s => s.t >= t).length;
      return { months: m, share: 100 * share };
    });
  }

  // 2. Follow up trials
  function funnel(trials, today) {
    const old = trials.filter(t => today - num(t.inquired) >= 30);   // recent inquiries haven't had time to finish
    const count = rows => ({ inquiries: rows.length, booked: rows.filter(t => t.trial_date).length, came: rows.filter(t => yes(t.came)).length, enrolled: rows.filter(t => t.enrolled).length });
    const by = Object.entries(group(old, t => t.source)).map(([source, r]) => ({ source, ...count(r), rate: 100 * count(r).enrolled / r.length })).sort((a, b) => b.rate - a.rate);
    const waited = old.filter(t => t.trial_date).map(t => ({ w: num(t.trial_date) - num(t.inquired), e: !!t.enrolled }));
    const rate = r => r.length ? 100 * r.filter(x => x.e).length / r.length : 0;
    const quick = waited.filter(x => x.w <= 7), slow = waited.filter(x => x.w > 7);
    const steps = count(old), names = [["inquiries", "booked", "book a trial"], ["booked", "came", "come to the trial"], ["came", "enrolled", "enroll"]];
    const leaks = names.map(([a, b, label]) => ({ label, lost: steps[a] - steps[b], rate: steps[a] ? 100 * steps[b] / steps[a] : 0 }));
    return { ...steps, by, leaks, worst: [...leaks].sort((a, b) => b.lost - a.lost)[0], wait: median(waited.map(x => x.w)), quick: { n: quick.length, rate: rate(quick) }, slow: { n: slow.length, rate: rate(slow) } };
  }
  function followUps(trials, today) {
    return trials.filter(t => yes(t.came) && !t.enrolled && today - num(t.trial_date) >= 0 && today - num(t.trial_date) <= 21)
      .map(t => ({ ...t, days: today - num(t.trial_date), held: today - num(t.trial_date) <= RULES.trialHoldHours / 24 })).sort((a, b) => a.days - b.days);
  }

  // 3. Best times. Bookings alone reward the times you already offer most, so compare with what was offered and what was asked for.
  const part = t => { const h = +t.split(":")[0]; return h < 12 ? "Morning" : h < 15 ? "12–3" : h < 17 ? "3–5" : h < 19 ? "5–7" : "After 7"; };
  function bestTimes(slots, requests, today) {
    const usable = slots.filter(s => today - num(s.opened) >= 14);   // newer openings haven't had a fair chance
    const offered = group(usable, s => s.day + " " + part(s.time)), asked = group(requests, r => r.day + " " + part(r.time));
    return [...new Set([...Object.keys(offered), ...Object.keys(asked)])].map(when => {
      const o = offered[when] || [], b = o.filter(s => s.booked), r = (asked[when] || []).length;
      const fill = o.length ? 100 * b.length / o.length : null;
      const advice = r >= 5 && (o.length < 8 || fill >= 60) ? "Open more" : o.length >= 8 && fill < 30 && r < 3 ? "Cut back" : o.length < 8 ? "Too few to judge" : "Keep";
      return { when, offered: o.length, booked: b.length, fill, asked: r, speed: median(b.map(s => num(s.booked) - num(s.opened))), advice };
    }).sort((a, b) => (b.asked + b.booked) - (a.asked + a.booked));
  }

  // 4. Make-up lessons. Finds the largest possible number of matches, giving first place to lessons that expire soonest.
  const mins = t => +t.split(":")[0] * 60 + +t.split(":")[1];
  const fits = (need, o) => need.instrument === o.instrument && num(o.date) <= num(need.expires) &&
    need.can.split(";").some(w => { const m = w.trim().match(/^(\w{3}) (\d+:\d\d)-(\d+:\d\d)$/); return m && m[1] === weekday(o.date) && mins(o.time) >= mins(m[2]) && mins(o.time) < mins(m[3]); });
  function matchMakeups(needs, openings, today) {
    const open = openings.filter(o => num(o.date) > today), left = needs.filter(n => num(n.expires) > today);
    const allowed = left.filter(n => (+n.used || 0) < RULES.makeupsPerYear).sort((a, b) => num(a.expires) - num(b.expires));
    const edges = allowed.map(n => open.map((o, i) => [o, i]).filter(([o]) => fits(n, o)).sort((a, b) => (b[0].teacher === n.teacher) - (a[0].teacher === n.teacher)).map(e => e[1]));
    const owner = {};
    const place = (n, seen) => edges[n].some(o => { if (seen.has(o)) return false; seen.add(o); if (owner[o] === undefined || place(owner[o], seen)) { owner[o] = n; return true; } return false; });
    allowed.forEach((_, n) => place(n, new Set()));
    const taken = new Set(); let simple = 0;   // the usual way: first request takes the first opening that fits
    left.filter(n => (+n.used || 0) < RULES.makeupsPerYear).forEach(n => { const i = open.findIndex((o, k) => !taken.has(k) && fits(n, o)); if (i >= 0) { taken.add(i); simple++; } });
    const matches = Object.entries(owner).map(([o, n]) => ({ need: allowed[n], opening: open[o] })).sort((a, b) => num(a.opening.date) - num(b.opening.date) || mins(a.opening.time) - mins(b.opening.time));
    const done = new Set(Object.values(owner));
    return { matches, simple, unmatched: allowed.filter((_, i) => !done.has(i)), overLimit: left.filter(n => (+n.used || 0) >= RULES.makeupsPerYear) };
  }
  return { parseCSV, num, text, weekday, signs, atRisk, lookBack, stay, funnel, followUps, bestTimes, matchMakeups, RULES, SIGNS, WARN, days };
})();
