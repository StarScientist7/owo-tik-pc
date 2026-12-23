/* OWO's ears (the phone's Groove.kt): hears the preview's own sound and works out how lively it is and where the beat falls.
   Only the preview uses it; downloads never come through here. */
class Groove {
  constructor(rate) {
    const N = 512, f = n => new Float32Array(n);
    this.rate = rate; this.step = Math.max(1, Math.floor(rate / 11025 + .5)); this.fps = rate / this.step / 256;
    this.atS = new Float64Array(2048); this.rBeats = new Float64Array(2048); this.rMood = f(2048); this.rSure = f(2048); this.rHit = f(2048); this.rBpm = f(2048);
    this.win = f(N).map((_, i) => .5 - .5 * Math.cos(2 * Math.PI * i / N));
    this.cs = f(N / 2).map((_, i) => Math.cos(2 * Math.PI * i / N)); this.sn = f(N / 2).map((_, i) => Math.sin(2 * Math.PI * i / N));
    this.rev = new Uint16Array(N).map((_, i) => { let r = 0; for (let b = 0; b < 9; b++) if (i >> b & 1) r |= 256 >> b; return r; });
    this.buf = f(N); this.re = f(N); this.im = f(N); this.last = f(N / 2 + 1); this.env = f(512); this.e2 = f(512); this.ac = f(258);
    this.grid = f(72).map((_, i) => 60 * Math.pow(2, i / 48)); this.score = f(72);                     // 60 to 170 beats a minute
    this.heard = 0; this.drums = this.kicks = this.gain = 0;                                           // the feel: survives a jump in the song
    this.bpm = 100; this.beats = this.pull = this.mean = 0; this.clear();
  }
  /** a jump in the song: forget the beat, keep the feel */
  clear() { this.fill = this.acc = this.accN = this.n = this.frames = this.head = this.sure = 0; this.env.fill(0); this.score.fill(0); this.last.fill(0); }

  /** fills o for the moment t (seconds); false = nothing heard around then */
  at(t, o) {
    const h = this.head, stop = Math.max(0, h - 2048 + 8); let i = h - 1;
    while (i >= stop && this.atS[i & 2047] > t) i--;
    if (i < stop || t - this.atS[i & 2047] > .4) return false;
    const a = i & 2047; o.mood = this.rMood[a]; o.sure = this.rSure[a]; o.hit = this.rHit[a]; o.bpm = this.rBpm[a];
    o.beats = this.rBeats[a] + (t - this.atS[a]) / 60 * this.rBpm[a]; return true;
  }
  /** sound (left, right; -1..1) that is heard from t on */
  hear(l, r, t) {
    for (let i = 0; i < l.length; i++) {
      this.acc += (l[i] + r[i]) / 2;
      if (++this.accN === this.step) {
        this.buf[this.fill++] = this.acc / this.step; this.acc = this.accN = 0;
        if (this.fill === 512) { this.hop(t + i / this.rate); this.buf.copyWithin(0, 256); this.fill = 256; }
      }
    }
  }
  hop(t) {
    const { re, im, buf, win, last, fps } = this; let e = 0;
    for (let i = 0; i < 512; i++) { re[i] = buf[i] * win[i]; im[i] = 0; if (i >= 256) e += buf[i] * buf[i]; }
    this.fft();
    this.gain += (Math.sqrt(e / 256) - this.gain) * Math.max(1 / (6 * fps), 1 / (this.heard + 1)); const g = 20 * .18 / (this.gain + .004);   // a quiet copy feels the same as a loud one
    let rise = 0, lo = 0, all = 0;
    for (let i = 0; i <= 256; i++) { const v = Math.log(1 + g * Math.sqrt(re[i] * re[i] + im[i] * im[i])), d = v - last[i]; last[i] = v; if (d > .7) rise++; if (d > 0) { all += d; if (i >= 1 && i <= 8) lo += d; } }
    this.heard++; if (this.frames++ === 0) all = lo = rise = 0;
    const on = 2 * lo + .3 * all;
    this.mean += (on - this.mean) * Math.max(1 / (1.5 * fps), 1 / this.frames);
    // how it feels: how often drums land (a jump across the whole range, or deep down), over about 5 s, quicker at the start. Not loudness
    const a = Math.max(1 / (5 * fps), 1 / (this.heard + fps));
    this.drums += ((rise > 100 ? 1 : 0) - this.drums) * a; this.kicks += ((lo > 6 ? 1 : 0) - this.kicks) * a;
    this.env[this.n & 511] = Math.max(0, on - this.mean); this.n++;
    if (this.n % 16 === 0 && this.n > fps * 2.5) this.tempo();
    this.beats += this.bpm / 60 / fps + this.pull;
    const i = this.head & 2047, c = v => Math.max(0, Math.min(1, v));
    this.atS[i] = t; this.rBeats[i] = this.beats; this.rSure[i] = this.sure; this.rBpm[i] = this.bpm; this.rHit[i] = c((on / (this.mean + .5) - 1.6) / 2.5);
    this.rMood[i] = c((this.drums + .35 * this.kicks - .035) / .065); this.head++;                      // 0 = a sad, still song; about 0.5 = a steady groove; 1 = a party
  }
  tempo() {
    const { env, e2, ac, grid, score, fps } = this, n = this.n, len = Math.min(n, 511, Math.floor(fps * 9));
    for (let i = 0; i < len; i++) e2[i] = env[(n - len + i) & 511];
    let m = 0; for (let i = 0; i < len; i++) m += e2[i]; m /= len;
    for (let i = 0; i < len; i++) e2[i] = Math.min(e2[i], 6 * m) - m;                                   // one loud bang must not run the show
    const max = Math.min(ac.length - 2, Math.floor(len * 3 / 4));
    for (let l = 0; l <= max; l++) { let s = 0; for (let i = l; i < len; i++) s += e2[i] * e2[i - l]; ac[l] = s / (len - l); }
    const z = ac[0] + 1e-6, WK = [0, 1, .9, .6, .9]; let best = 0;
    for (let g = 0; g < 72; g++) {
      const p = 60 * fps / grid[g]; let s = 0, w = 0;
      for (let k = 1; k <= 4; k++) { const x = p * k; if (x > max - 1) break; const j = Math.floor(x), f = x - j, v = Math.max(ac[j] * (1 - f) + ac[j + 1] * f, k > 1 ? Math.max(ac[j], ac[j + 1]) : 0); s += v * WK[k]; w += WK[k]; }
      const oct = Math.log(grid[g] / 105) / .6931, v = (w > 0 ? s / w / z : 0) * Math.exp(-.5 * oct * oct / (.75 * .75));
      score[g] = score[g] * .88 + v * .12; if (score[g] > score[best]) best = g;
    }
    const got = grid[best];
    if (Math.abs(got / this.bpm - 1) > .03) { if (score[best] > 1.08 * this.near(this.bpm)) this.bpm = got; } else this.bpm += (got - this.bpm) * .15;
    const c = v => Math.max(0, Math.min(1, v)), here = this.near(this.bpm); let all = 0; for (const v of score) all += Math.abs(v);
    this.sure += (c(here / (1e-4 + all / 72) - 1.2) * c(here * 6) - this.sure) * .25;
    // where in the beat are we: slide a comb over the last few beats
    const p = 60 * fps / this.bpm; let bs = -1e9, bi = 0;
    for (let o = 0; o < 24; o++) { let s = 0, w = 1, x = len - 1 - p * o / 24;
      for (let k = 0; k < 8; k++) { if (x < 1) break; const j = Math.floor(x); s += w * (e2[j] + .5 * (e2[j - 1] + (j + 1 < len ? e2[j + 1] : 0))); w *= .9; x -= p; }
      if (s > bs) { bs = s; bi = o; } }
    let err = bi / 24 - (this.beats - Math.floor(this.beats)); err -= Math.round(err); this.pull = err * .35 / 16;
  }
  near(b) { return this.score[Math.max(0, Math.min(71, Math.floor(Math.log(b / 60) / .6931 * 48 + .5)))]; }
  fft() {
    const { re, im, cs, sn, rev } = this;
    for (let i = 0; i < 512; i++) { const j = rev[i]; if (j > i) { const t = re[i]; re[i] = re[j]; re[j] = t; } }
    for (let len = 2; len <= 512; len *= 2) { const h = len / 2, st = 512 / len;
      for (let i = 0; i < 512; i += len) for (let k = 0; k < h; k++) { const c = cs[k * st], s = -sn[k * st], a = i + k, b = a + h, xr = re[b] * c - im[b] * s, xi = re[b] * s + im[b] * c;
        re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi; } }
  }
}
if (typeof module !== 'undefined') module.exports = Groove;
