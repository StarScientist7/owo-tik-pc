// A small QR maker for TIK's own short links (the phone's Qr.kt): up to 53 letters, 29x29 squares, nothing fetched from anywhere.
const QR = (() => {
  const SIZE = 29, DATA = 55, FIX = 15, exp = [], log = [];
  for (let i = 0, x = 1; i < 255; i++) { exp[i] = x; log[x] = i; x <<= 1; if (x > 255) x ^= 0x11D; } for (let i = 255; i < 512; i++) exp[i] = exp[i - 255];
  const mul = (a, b) => a && b ? exp[log[a] + log[b]] : 0, grid = v => Array.from({ length: SIZE }, () => Array(SIZE).fill(v));
  const MASK = [(r, c) => (r + c) % 2, r => r % 2, (r, c) => c % 3, (r, c) => (r + c) % 3, (r, c) => ((r >> 1) + Math.floor(c / 3)) % 2, (r, c) => r * c % 2 + r * c % 3, (r, c) => (r * c % 2 + r * c % 3) % 2, (r, c) => ((r + c) % 2 + r * c % 3) % 2];
  function bad(q) { let n = 0;
    for (const at of [(a, b) => q[a][b], (a, b) => q[b][a]]) for (let a = 0; a < SIZE; a++) { let run = 1;
      for (let b = 1; b <= SIZE; b++) if (b < SIZE && at(a, b) === at(a, b - 1)) run++; else { if (run >= 5) n += run - 2; run = 1; }
      for (let b = 0; b <= SIZE - 11; b++) for (const s of ['10111010000', '00001011101']) if ([...s].every((x, i) => at(a, b + i) === (x === '1'))) n += 40; }
    for (let r = 0; r < SIZE - 1; r++) for (let c = 0; c < SIZE - 1; c++) if (q[r][c] === q[r][c + 1] && q[r][c] === q[r + 1][c] && q[r][c] === q[r + 1][c + 1]) n += 3;
    return n + Math.abs(Math.trunc(q.flat().filter(Boolean).length * 20 / (SIZE * SIZE)) - 10) * 10; }
  /** rows of dark (true) and light squares, or null when the text is too long */
  function of(text) {
    const t = new TextEncoder().encode(text); if (t.length > 53) return null;
    const bits = [], put = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push(v >> i & 1); };
    put(4, 4); put(t.length, 8); t.forEach(b => put(b, 8)); put(0, Math.min(4, DATA * 8 - bits.length)); while (bits.length % 8) bits.push(0);
    for (let pad = 0xEC; bits.length < DATA * 8; pad ^= 0xEC ^ 0x11) put(pad, 8);
    const d = Array.from({ length: DATA }, (_, i) => bits.slice(i * 8, i * 8 + 8).reduce((a, b) => a * 2 + b, 0));
    let gen = [1]; for (let i = 0; i < FIX; i++) { const g = Array(gen.length + 1).fill(0); gen.forEach((v, j) => { g[j] ^= v; g[j + 1] ^= mul(v, exp[i]); }); gen = g; }
    const rem = Array(FIX).fill(0); for (const b of d) { const f = b ^ rem.shift(); rem.push(0); for (let i = 0; i < FIX; i++) rem[i] ^= mul(gen[i + 1], f); }
    const all = [...d, ...rem], m = grid(false), set = grid(false);
    const dot = (r, c, on) => { if (r >= 0 && c >= 0 && r < SIZE && c < SIZE) { m[r][c] = on; set[r][c] = true; } };
    for (const [r0, c0] of [[0, 0], [0, SIZE - 7], [SIZE - 7, 0]]) for (let r = -1; r < 8; r++) for (let c = -1; c < 8; c++) { const ring = Math.max(Math.abs(r - 3), Math.abs(c - 3)); dot(r0 + r, c0 + c, ring !== 2 && ring !== 4); }
    for (let r = -2; r < 3; r++) for (let c = -2; c < 3; c++) dot(22 + r, 22 + c, Math.max(Math.abs(r), Math.abs(c)) !== 1);
    for (let i = 8; i < SIZE - 8; i++) { dot(6, i, i % 2 === 0); dot(i, 6, i % 2 === 0); }
    const format = (k, to) => { const v = 8 | k; let e = v << 10; for (let i = 4; i >= 0; i--) if (e >> (i + 10) & 1) e ^= 0x537 << i;
      const f = (v << 10 | e) ^ 0x5412, b = i => (f >> i & 1) === 1;
      for (let i = 0; i < 6; i++) to[i][8] = b(i); to[7][8] = b(6); to[8][8] = b(7); to[8][7] = b(8); for (let i = 9; i < 15; i++) to[8][14 - i] = b(i);
      for (let i = 0; i < 8; i++) to[8][SIZE - 1 - i] = b(i); for (let i = 8; i < 15; i++) to[SIZE - 15 + i][8] = b(i); to[SIZE - 8][8] = true; };
    for (let i = 0; i < 9; i++) set[8][i] = set[i][8] = true; for (let i = 0; i < 8; i++) set[8][SIZE - 1 - i] = set[SIZE - 1 - i][8] = true;
    let i = 0, up = true;
    for (let c = SIZE - 1; c > 0; c -= 2) { if (c === 6) c--;
      for (let k = 0; k < SIZE; k++) { const r = up ? SIZE - 1 - k : k; for (const cc of [c, c - 1]) if (!set[r][cc]) { m[r][cc] = i < all.length * 8 && (all[i >> 3] >> (7 - i % 8) & 1) === 1; i++; } } up = !up; }
    return MASK.map((f, k) => { const q = m.map((row, r) => row.map((v, c) => v !== (!set[r][c] && f(r, c) === 0))); format(k, q); return [bad(q), q]; }).reduce((a, b) => b[0] < a[0] ? b : a)[1];
  }
  /** always dark on white, whatever the theme, so any camera reads it; whole pixels and the empty border scanners need */
  function draw(cv, text, px = 5) { const q = of(text); if (!q) { cv.style.display = 'none'; return false; }
    const x = cv.getContext('2d'); cv.width = cv.height = (SIZE + 8) * px; x.fillStyle = '#fff'; x.fillRect(0, 0, cv.width, cv.height); x.fillStyle = '#121212';
    q.forEach((row, r) => row.forEach((on, c) => on && x.fillRect((c + 4) * px, (r + 4) * px, px, px))); return true; }
  return { of, draw };
})();
