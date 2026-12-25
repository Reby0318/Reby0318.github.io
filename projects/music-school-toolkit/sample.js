// A made-up school. Nothing here describes real students, families or teachers.
var Sample = function (seed) {
  let a = seed || 7; const rnd = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const pick = l => l[Math.floor(rnd() * l.length)], T = Tools, today = T.num("2026-12-18"), start = today - 540, d = T.text;
  const kinds = ["Piano", "Piano", "Piano", "Violin", "Violin", "Guitar", "Cello", "Voice"], teachers = { Piano: ["Teacher A", "Teacher B", "Teacher C"], Violin: ["Teacher D", "Teacher E"], Guitar: ["Teacher F"], Cello: ["Teacher G"], Voice: ["Teacher H"] };
  const students = [], lessons = [], trials = [], slots = [], requests = [], needs = [], openings = [];
  for (let i = 1; i <= 160; i++) {
    const instrument = pick(kinds), began = start + Math.floor(rnd() * 500), s = { id: "S" + String(i).padStart(3, "0"), instrument, teacher: pick(teachers[instrument]), started: d(began), ended: "", monthly_fee: pick([265, 320, 395, 450, 595]) };
    const soon = i % 18 === 0, leaves = soon ? today + 12 : rnd() < .42 ? began + 60 + Math.floor(rnd() * 330) : null, warns = soon || rnd() < .7;
    if (leaves && leaves <= today) s.ended = d(leaves);
    for (let t = began; t <= Math.min(today, leaves || 1e9); t += 7) {
      const fading = leaves && warns && leaves - t < 50, miss = rnd() < (fading ? .62 : .09);
      lessons.push({ student: s.id, date: d(t), status: miss ? (rnd() < .5 ? "absent" : "cancelled") : "attended", made_up: miss && rnd() < .45 ? "yes" : "" });
    }
    students.push(s);
  }
  const odds = { Referral: .5, "Google search": .27, Yelp: .22, "Social media": .13 };
  for (let i = 1; i <= 260; i++) {
    const source = pick(["Referral", "Google search", "Google search", "Google search", "Yelp", "Social media"]), day = today - Math.floor(rnd() * 360), wait = 1 + Math.floor(rnd() * 20);
    const booked = rnd() < .66 && day + wait <= today, came = booked && rnd() < (wait <= 7 ? .9 : .74), joined = came && rnd() < odds[source] * (wait <= 7 ? 1.9 : 1.25), when = day + wait + 1 + Math.floor(rnd() * 9);
    trials.push({ id: "T" + String(i).padStart(3, "0"), inquired: d(day), source, instrument: pick(kinds), trial_date: booked ? d(day + wait) : "", came: booked ? (came ? "yes" : "no") : "", enrolled: joined && when <= today ? d(when) : "" });
  }
  // The trap: Saturday is rarely offered but often asked for. Weekday early afternoons are offered often and rarely taken.
  const plan = [["Mon", "13:30", 24, .18, 0], ["Tue", "13:30", 22, .2, 0], ["Mon", "16:00", 26, .72, 9], ["Tue", "16:00", 24, .68, 6], ["Wed", "16:00", 26, .7, 7], ["Thu", "16:00", 18, .66, 4], ["Fri", "16:00", 20, .5, 1], ["Mon", "18:00", 22, .55, 3], ["Wed", "18:00", 20, .52, 2], ["Thu", "18:00", 16, .5, 2], ["Fri", "18:00", 18, .24, 0], ["Tue", "19:15", 20, .34, 1], ["Sat", "10:00", 6, 1, 31], ["Sat", "13:00", 0, 0, 17], ["Sun", "11:00", 2, 1, 12]];
  for (const [day, time, n, p, asks] of plan) {
    for (let i = 0; i < n; i++) { const o = today - 20 - Math.floor(rnd() * 200); slots.push({ day, time, opened: d(o), booked: rnd() < p ? d(o + 1 + Math.floor(rnd() * (p > .6 ? 5 : 13))) : "" }); }
    for (let i = 0; i < asks; i++) requests.push({ day, time });
  }
  const hours = ["15:00-17:00", "16:00-19:00", "17:00-20:00", "14:00-16:00"], here = students.filter(s => !s.ended);
  for (let i = 0; i < 26; i++) { const s = pick(here), w = [...new Set([pick(T.days.slice(0, 6)), pick(T.days.slice(0, 5))])]; needs.push({ student: s.id, instrument: s.instrument, teacher: s.teacher, expires: d(today + 5 + Math.floor(rnd() * 40)), used: String(rnd() < .12 ? 2 : rnd() < .4 ? 1 : 0), can: w.map(x => x + " " + (x === "Sat" ? "09:00-13:00" : pick(hours))).join("; ") }); }
  for (let i = 0; i < 46; i++) { const instrument = pick(kinds); const o = { teacher: pick(teachers[instrument]), instrument, date: d(today + 1 + Math.floor(rnd() * 20)), time: pick(["10:00", "15:00", "15:30", "16:00", "16:30", "17:30", "18:30"]) }; if (o.date < "2026-12-24" || o.date > "2027-01-02") openings.push(o); }
  return { today: d(today), students, lessons, trials, slots, requests, needs, openings };
};
