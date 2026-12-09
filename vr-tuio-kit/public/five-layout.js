// 벽 3면 + 바닥 2면에 걸친 창 하나에서 각 화면의 자리(창 안 픽셀)를 알려 준다.
//   launch.js all 이 주소 뒤에 #walls=좌;정면;우&floors=바닥왼;바닥오 (x,y,w,h) 를 붙인다.
//   그 값은 localStorage 에 저장해 두고, 창이 5면에 안 맞으면(집 PC 시험) 창을 5칸으로 나눈다.
// 사용: FiveLayout.rects() → {left,front,right,floorL,floorR: {x,y,w,h}},  FiveLayout.at(x,y) → 'front' 등
(function () {
  const KEY = 'five.screens', IDS = ['left', 'front', 'right', 'floorL', 'floorR'];
  const NAMES = { left: '왼쪽 벽', front: '정면 벽', right: '오른쪽 벽', floorL: '바닥 왼쪽', floorR: '바닥 오른쪽' };
  const parse = (s) => (s || '').split(';').map((t) => t.split(',').map(Number)).filter((a) => a.length === 4 && a.every(isFinite));
  (function fromHash() {
    const h = decodeURIComponent(location.hash || '');
    const w = parse((/walls=([-\d,;]+)/.exec(h) || [])[1]), f = parse((/floors=([-\d,;]+)/.exec(h) || [])[1]);
    if (w.length !== 3) return;
    const all = [...w, ...(f.length === 2 ? f : [])], o = {};
    all.forEach((a, i) => (o[IDS[i]] = { x: a[0], y: a[1], w: a[2], h: a[3] }));
    try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {}
  })();
  function origin() {
    const bx = Math.max(0, (outerWidth - innerWidth) / 2);
    return { x: screenX + bx, y: screenY + Math.max(0, outerHeight - innerHeight - bx) };
  }
  let mode = 'split';
  function rects() {
    const W = innerWidth, H = innerHeight;
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(KEY)); } catch (e) {}
    if (saved && IDS.every((k) => saved[k])) {
      const o = origin(), R = {};
      let ok = true;
      for (const k of IDS) {
        const s = saved[k], x0 = Math.max(0, s.x - o.x), y0 = Math.max(0, s.y - o.y);
        const x1 = Math.min(W, s.x - o.x + s.w), y1 = Math.min(H, s.y - o.y + s.h);
        if (x1 - x0 < 50 || y1 - y0 < 50) { ok = false; break; }
        R[k] = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
      }
      if (ok) { mode = 'screens'; return R; }
    }
    // 집 PC 시험: 창을 5칸으로 (벽 3 + 바닥 2)
    mode = 'split';
    const R = {}, cw = W / 5;
    IDS.forEach((k, i) => (R[k] = { x: Math.round(i * cw), y: 0, w: Math.round(cw), h: H }));
    return R;
  }
  function at(x, y, R) {
    R = R || rects();
    for (const k of IDS) { const r = R[k]; if (x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h) return k; }
    return null;
  }
  window.FiveLayout = { IDS, NAMES, rects, at, mode: () => mode, isWall: (k) => k === 'left' || k === 'front' || k === 'right' };
})();
