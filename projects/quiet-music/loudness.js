// Measures loudness (ITU-R BS.1770-6: K-weighting and gating) and true peak, then applies Spotify's published playback rule.
// True peak uses 4x oversampling with its own interpolation filter, not the ITU example filter, and has not yet been checked against EBU Tech 3341's test signals.
const Loudness = {
  TARGET: -14, CEILING: -1,
  filter(x, b0, b1, b2, a1, a2) { const y = new Float32Array(x.length); let x1 = 0, x2 = 0, y1 = 0, y2 = 0; for (let i = 0; i < x.length; i++) { const v = b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = x[i]; y2 = y1; y1 = v; y[i] = v; } return y; },
  // channels: mono or stereo samples at 48,000 per second
  lufs(channels) {
    const hop = 4800, n = channels[0].length, count = Math.floor(n / hop) - 3, power = new Float64Array(Math.max(0, count)); if (count < 1) return -Infinity;
    for (const c of channels) {
      const k = this.filter(this.filter(c, 1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, .73248077421585), 1, -2, 1, -1.99004745483398, .99007225036621);
      const part = new Float64Array(count + 3); for (let i = 0; i < part.length; i++) { let s = 0; for (let j = i * hop; j < (i + 1) * hop; j++) s += k[j] * k[j]; part[i] = s; }
      for (let i = 0; i < count; i++) power[i] += (part[i] + part[i + 1] + part[i + 2] + part[i + 3]) / (4 * hop);
    }
    const lk = p => -.691 + 10 * Math.log10(p), mean = a => a.reduce((s, v) => s + v, 0) / a.length;
    const loud = [...power].filter(p => p > 0 && lk(p) > -70); if (!loud.length) return -Infinity;
    const gate = lk(mean(loud)) - 10; return lk(mean(loud.filter(p => lk(p) > gate)));
  },
  // Looks between the samples (4 times finer), because the real peak often falls there
  peak(channels) {
    let top = 0; for (const c of channels) for (let i = 0; i < c.length; i++) { const v = Math.abs(c[i]); if (v > top) top = v; } if (!top) return -Infinity;
    const T = 12, w = [.25, .5, .75].map(f => Array.from({ length: 2 * T }, (_, j) => { const d = j - T + 1 - f; return Math.sin(Math.PI * d) / (Math.PI * d) * (.5 + .5 * Math.cos(Math.PI * d / T)); })); let best = top;
    for (const c of channels) for (let i = T; i < c.length - T; i++) if (Math.abs(c[i]) > top * .6 || Math.abs(c[i + 1]) > top * .6) for (const h of w) { let s = 0; for (let j = 0; j < 2 * T; j++) s += h[j] * c[i + j - T + 1]; if (Math.abs(s) > best) best = Math.abs(s); }
    return 20 * Math.log10(best);
  },
  play(lufs, peak) { const want = this.TARGET - lufs, room = this.CEILING - peak, gain = want <= 0 ? want : Math.max(0, Math.min(want, room)); return { gain, level: lufs + gain, short: Math.max(0, this.TARGET - lufs - gain) }; }
};
