// Night valley of glowing flowers, written for this page (three.js r160).
// A camera path runs down the valley; the pipeline stages are glowing nodes along it, joined by an
// edge that every search travels along.
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

const MOBILE = matchMedia("(max-width: 820px)").matches || /Mobi|Android/i.test(navigator.userAgent);
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------------------------------------------------------------------------------- terrain
const pathX = z => 26 * Math.sin(z / 110) + 8 * Math.sin(z / 37);
function ground(x, z) {
  const dx = x - pathX(z);
  const walls = 34 * (1 - Math.exp(-dx * dx / 3500));
  const n = 2.2 * Math.sin(x * 0.045 + z * 0.02) * Math.cos(z * 0.037 - x * 0.01)
          + 1.2 * Math.sin(x * 0.13) * Math.sin(z * 0.11) + 0.5 * Math.sin(x * 0.31 + z * 0.27);
  return walls + n;
}

let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

function glowTexture(inner = "rgba(255,250,235,1)", mid = "rgba(255,240,210,0.35)") {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, inner);
  grd.addColorStop(0.18, mid);
  grd.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// ---------------------------------------------------------------------------------- shaders
const FLOWER_VS = /* glsl */`
uniform float uTime, uPR, uScale, uAspect, uLock;
uniform vec2 uMouse;
attribute float aSize, aSeed, aKind;
attribute vec3 aColor;
varying vec3 vColor; varying float vGlow, vAlpha, vRot, vKind;
float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){
  vec3 p = position;
  p.y += sin(uTime * 0.8 + aSeed * 6.283) * 0.12;
  p.x += sin(uTime * 0.5 + aSeed * 12.0) * 0.08;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  float dist = -mv.z;
  vec4 clip = projectionMatrix * mv;
  vec2 ndc = clip.xy / clip.w;
  vec2 d = ndc - uMouse; d.x *= uAspect;
  float r = length(d);
  float near = ss(90.0, 6.0, dist);
  float push = exp(-r * r * 14.0) * 0.14 * near;
  vec2 dir = r > 1e-4 ? d / r : vec2(0.0);
  dir.x /= uAspect;
  ndc += dir * push;
  clip.xy = ndc * clip.w;
  gl_Position = clip;
  float bloom = ss(150.0, 22.0, dist);           // flowers open as the camera nears
  float leaf = step(0.5, aKind);
  float grow = mix(bloom, ss(40.0, 140.0, dist) * 0.8 + 0.2, leaf);
  gl_PointSize = min(aSize * mix(0.22, 1.0, grow) * uScale * uPR / max(dist, 1.0), 180.0);
  vGlow = exp(-r * r * 26.0) * near * 1.6 + uLock * bloom * 0.7;
  vColor = aColor;
  vAlpha = ss(330.0, 150.0, dist) * ss(0.4, 2.5, dist);
  vRot = aSeed * 6.283;
  vKind = aKind;
}`;

const FLOWER_FS = /* glsl */`
varying vec3 vColor; varying float vGlow, vAlpha, vRot, vKind;
float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float r = length(uv);
  float a = atan(uv.y, uv.x) + vRot;
  vec3 col; float alpha;
  if (vKind < 0.5) {
    float petals = 0.62 + 0.38 * cos(5.0 * a);
    float shape = ss(petals, petals - 0.3, r);
    float core = ss(0.28, 0.0, r);
    col = vColor * shape * 0.85 + vec3(1.0, 0.94, 0.82) * core * 0.9;
    alpha = max(shape * 0.8, core);
  } else {
    vec2 q = vec2(cos(vRot) * uv.x - sin(vRot) * uv.y, sin(vRot) * uv.x + cos(vRot) * uv.y);
    float leaf = ss(1.0, 0.7, length(q * vec2(1.0, 2.6)));
    col = vColor * leaf * 0.55;
    alpha = leaf * 0.55;
  }
  col *= 1.0 + vGlow * 2.4;
  alpha *= vAlpha;
  if (alpha < 0.01) discard;
  gl_FragColor = vec4(col, alpha);
}`;

const DUST_VS = /* glsl */`
uniform float uTime, uPR; uniform vec3 uCam;
attribute float aSeed;
varying float vA;
float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){
  vec3 box = vec3(60.0, 24.0, 60.0);
  vec3 p = position + vec3(sin(uTime * 0.2 + aSeed * 9.0) * 2.0, uTime * 0.35, cos(uTime * 0.15 + aSeed * 7.0) * 2.0);
  p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float d = -mv.z;
  gl_PointSize = uPR * (1.0 + aSeed * 2.0) * 22.0 / max(d, 1.0);
  vA = ss(30.0, 6.0, d) * (0.4 + 0.6 * sin(uTime * 1.3 + aSeed * 30.0) * 0.5 + 0.3);
}`;
const DUST_FS = /* glsl */`
varying float vA;
float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){ float r = length(gl_PointCoord * 2.0 - 1.0); float a = ss(1.0, 0.0, r) * vA;
  if (a < 0.01) discard; gl_FragColor = vec4(vec3(1.0, 0.92, 0.75) * a, a); }`;

const FINAL_PASS = {
  uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uSpeed: { value: 0 } },
  vertexShader: `varying vec2 vUv; float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse; uniform float uTime, uSpeed; varying vec2 vUv;
    float rand(vec2 c){ return fract(sin(dot(c, vec2(12.9898, 78.233))) * 43758.5453); }
    float ss(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
void main(){
      vec2 d = vUv - 0.5;
      float split = 0.0012 + uSpeed * 0.006;
      vec3 c = vec3(texture2D(tDiffuse, vUv + d * split).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv - d * split).b);
      float v = ss(0.98 - uSpeed * 0.3, 0.22, length(d) * 1.25);
      c *= mix(0.3, 1.0, v);
      c += (rand(vUv * 1000.0 + fract(uTime)) - 0.5) * 0.03;
      gl_FragColor = vec4(c, 1.0);
    }`,
};

// ---------------------------------------------------------------------------------- scene
export function initValley({ host, stations, onReady, onProgress, onFrame }) {
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: true });
  const PR = Math.min(devicePixelRatio || 1, MOBILE ? 1.4 : 1.35);   // retina at full density costs ~2x the GPU for little visible gain
  renderer.setPixelRatio(PR);
  renderer.setSize(innerWidth, innerHeight);
  renderer.setClearColor(0x020306, 1);
  renderer.domElement.setAttribute("data-dynamic", "");   // liquid glass re-reads it every frame
  host.insertBefore(renderer.domElement, host.firstChild);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x03050a, 0.0085);
  const camera = new THREE.PerspectiveCamera(MOBILE ? 68 : 58, innerWidth / innerHeight, 0.1, 1500);

  // camera path down the valley
  const pts = [];
  for (let z = 30; z >= -680; z -= 30) {
    const x = pathX(z);
    pts.push(new THREE.Vector3(x, ground(x, z) + 5.2, z));
  }
  const path = new THREE.CatmullRomCurve3(pts, false, "centripetal");
  const T_END = 0.9;            // camera stops short of the last node so it sits in front of you

  // terrain
  const tg = new THREE.PlaneGeometry(460, 860, MOBILE ? 110 : 160, MOBILE ? 200 : 300);
  tg.rotateX(-Math.PI / 2);
  tg.translate(0, 0, -330);
  const tp = tg.attributes.position, cols = [];
  const lo = new THREE.Color(0x030507), hi = new THREE.Color(0x0e1a1c);
  for (let i = 0; i < tp.count; i++) {
    const x = tp.getX(i), z = tp.getZ(i), y = ground(x, z);
    tp.setY(i, y);
    const c = lo.clone().lerp(hi, THREE.MathUtils.smoothstep(y, -2, 26));
    cols.push(c.r, c.g, c.b);
  }
  tg.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
  tg.computeVertexNormals();
  scene.add(new THREE.Mesh(tg, new THREE.MeshBasicMaterial({ vertexColors: true })));

  // flowers + leaves
  const PALETTE = [0xf5efe2, 0xf5efe2, 0x8fe9dc, 0x8fe9dc, 0xffc9a3, 0xff9fb2, 0xc7a8ff, 0xffd27a].map(h => new THREE.Color(h));
  const LEAF = [0x2f6b55, 0x3f8a6a, 0x26584a].map(h => new THREE.Color(h));
  const pos = [], col = [], size = [], sd = [], kind = [];
  function addFlower(x, y, z, c, s, k) { pos.push(x, y, z); col.push(c.r, c.g, c.b); size.push(s); sd.push(rnd()); kind.push(k); }
  const N = MOBILE ? 16000 : 36000;
  for (let i = 0; i < N; i++) {
    const z = 40 - rnd() * 740;
    const side = rnd() < 0.5 ? -1 : 1;
    const dx = side * (2.4 + Math.pow(rnd(), 1.7) * 170);
    const x = pathX(z) + dx, y = ground(x, z) + 0.25 + rnd() * 0.9;
    const leaf = rnd() < 0.3;
    addFlower(x, y, z, leaf ? LEAF[(rnd() * 3) | 0] : PALETTE[(rnd() * PALETTE.length) | 0], (leaf ? 1.4 : 0.7) + rnd() * 1.1, leaf ? 1 : 0);
  }

  // stations: a glowing node on alternating sides of the path, with a bed of its own colour
  const glowTex = glowTexture();
  const nodes = stations.map(st => {
    const p = path.getPointAt(st.s);
    const tan = path.getTangentAt(st.s);
    const right = new THREE.Vector3().crossVectors(tan, new THREE.Vector3(0, 1, 0)).normalize();
    const at = p.clone().addScaledVector(right, st.side * 9);
    at.y = ground(at.x, at.z) + 3.2;
    const c = new THREE.Color(st.color);
    const dim = c.clone().multiplyScalar(0.55);
    for (let i = 0; i < (MOBILE ? 220 : 380); i++) {
      const a = rnd() * Math.PI * 2, r = 2 + Math.pow(rnd(), 0.8) * 16;
      const x = at.x + Math.cos(a) * r, z = at.z + Math.sin(a) * r;
      addFlower(x, ground(x, z) + 0.3 + rnd() * 0.6, z, dim, 0.7 + rnd() * 1.0, 0);
    }
    const orb = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: c, opacity: 0.7, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    orb.scale.setScalar(5);
    orb.position.copy(at);
    scene.add(orb);
    const core = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffffff, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    core.scale.setScalar(1.4);
    core.position.copy(at);
    scene.add(core);
    return { at, orb, core, c, st };
  });

  const fg = new THREE.BufferGeometry();
  fg.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  fg.setAttribute("aColor", new THREE.Float32BufferAttribute(col, 3));
  fg.setAttribute("aSize", new THREE.Float32BufferAttribute(size, 1));
  fg.setAttribute("aSeed", new THREE.Float32BufferAttribute(sd, 1));
  fg.setAttribute("aKind", new THREE.Float32BufferAttribute(kind, 1));
  const fu = {
    uTime: { value: 0 }, uPR: { value: PR }, uScale: { value: innerHeight * 0.32 }, uAspect: { value: innerWidth / innerHeight },
    uMouse: { value: new THREE.Vector2(9, 9) }, uLock: { value: 0 },
  };
  const flowers = new THREE.Points(fg, new THREE.ShaderMaterial({
    uniforms: fu, vertexShader: FLOWER_VS, fragmentShader: FLOWER_FS,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  }));
  flowers.frustumCulled = false;
  scene.add(flowers);

  // the edge: where your search enters, through every node, to the last one
  const startAt = path.getPointAt(0.035).clone();
  startAt.y -= 1.6;
  const edgeCurve = new THREE.CatmullRomCurve3([startAt, ...nodes.map(n => n.at)], false, "centripetal");
  const edge = new THREE.Mesh(new THREE.TubeGeometry(edgeCurve, 900, 0.035, 6, false), new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `varying float vD; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vD = -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying float vD; void main(){ float a = clamp((vD - 3.0) / 22.0, 0.0, 1.0) * clamp((260.0 - vD) / 140.0, 0.0, 1.0) * 0.38;
      gl_FragColor = vec4(vec3(0.75, 0.96, 0.92) * a, a); }`,
  }));
  scene.add(edge);
  const pulses = [];
  const pulseMat = new THREE.SpriteMaterial({ map: glowTex, color: 0xfff6e0, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
  function pulse(strength = 1) {
    if (pulses.length > 14) return;
    const s = new THREE.Sprite(pulseMat);
    s.scale.setScalar(2.4 + strength * 1.2);
    scene.add(s);
    pulses.push({ s, u: 0, v: 0.16 + strength * 0.05 });
  }

  // dust, stars, moon
  const dg = new THREE.BufferGeometry(), dp = [], ds = [];
  for (let i = 0; i < (MOBILE ? 350 : 700); i++) { dp.push((rnd() - 0.5) * 60, (rnd() - 0.5) * 24, (rnd() - 0.5) * 60); ds.push(rnd()); }
  dg.setAttribute("position", new THREE.Float32BufferAttribute(dp, 3));
  dg.setAttribute("aSeed", new THREE.Float32BufferAttribute(ds, 1));
  const du = { uTime: fu.uTime, uPR: { value: PR }, uCam: { value: new THREE.Vector3() } };
  const dust = new THREE.Points(dg, new THREE.ShaderMaterial({ uniforms: du, vertexShader: DUST_VS, fragmentShader: DUST_FS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  dust.frustumCulled = false;
  scene.add(dust);

  const sg = new THREE.BufferGeometry(), sp = [];
  for (let i = 0; i < 1600; i++) {
    const th = rnd() * Math.PI * 2, ph = Math.acos(rnd() * 0.85 + 0.12);
    sp.push(Math.cos(th) * Math.sin(ph) * 900, Math.cos(ph) * 900, Math.sin(th) * Math.sin(ph) * 900 - 300);
  }
  sg.setAttribute("position", new THREE.Float32BufferAttribute(sp, 3));
  scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xcfd8e6, size: 1.6, sizeAttenuation: false, fog: false, transparent: true, opacity: 0.7 })));
  const moon = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture("rgba(255,244,222,0.9)", "rgba(255,230,200,0.12)"), fog: false, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  moon.scale.setScalar(260);
  moon.position.set(-120, 210, -900);
  scene.add(moon);

  // post
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth / 2, innerHeight / 2), 0.95, 0.55, 0.12);   // bloom is a blur: half resolution looks the same
  composer.addPass(bloom);
  const fin = new ShaderPass(FINAL_PASS);
  composer.addPass(fin);
  composer.addPass(new OutputPass());

  // input: virtual scroll + mouse
  let target = 0, t = 0, lastT = 0, speed = 0, lock = 0;
  const mouse = new THREE.Vector2(0, 0), mouseS = new THREE.Vector2(0, 0);
  addEventListener("wheel", e => { target = THREE.MathUtils.clamp(target + e.deltaY * 0.00022, 0, 1); }, { passive: true });
  let ty = null;
  // Activity: the scene renders at full rate only while something is happening.
  let lastInput = performance.now(), lastRender = 0, focused = document.hasFocus();
  const wake = () => { lastInput = performance.now(); };
  for (const ev of ["wheel", "touchstart", "touchmove", "pointermove", "pointerdown", "keydown"]) addEventListener(ev, wake, { passive: true });
  addEventListener("focus", () => { focused = true; wake(); });
  addEventListener("blur", () => { focused = false; });
  addEventListener("touchstart", e => { ty = e.touches[0].clientY; }, { passive: true });
  addEventListener("touchmove", e => {
    if (ty == null) return;
    const y = e.touches[0].clientY;
    target = THREE.MathUtils.clamp(target + (ty - y) * 0.0011, 0, 1);
    ty = y;
  }, { passive: true });
  addEventListener("touchend", () => { ty = null; });
  addEventListener("keydown", e => {
    if (document.activeElement && /^(INPUT|TEXTAREA|BUTTON|A)$/.test(document.activeElement.tagName)) return;
    if (document.querySelector(".modal.show")) return;
    if (["ArrowDown", "PageDown", " "].includes(e.key)) target = Math.min(1, target + 0.06);
    if (["ArrowUp", "PageUp"].includes(e.key)) target = Math.max(0, target - 0.06);
  });
  addEventListener("pointermove", e => {
    mouse.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    fu.uMouse.value.copy(mouse);
  });
  addEventListener("pointerleave", () => fu.uMouse.value.set(9, 9));
  addEventListener("resize", () => {
    renderer.setSize(innerWidth, innerHeight);
    composer.setSize(innerWidth, innerHeight);
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    fu.uScale.value = innerHeight * 0.32;
    fu.uAspect.value = innerWidth / innerHeight;
  });

  const clock = new THREE.Clock();
  let first = true;
  const look = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), right = new THREE.Vector3();
  function frame(now) {
    requestAnimationFrame(frame);
    // full rate while you scroll, move, type or something animates; then 24 fps, 12 fps after 20 s idle, 6 fps unfocused
    const idle = now - lastInput;
    const busy = idle < 2500 || Math.abs(target - t) > 0.0008 || pulses.length > 0 || lock > 0.02 || first;
    const fps = busy ? 0 : !focused ? 6 : idle > 20000 ? 12 : 24;
    if (fps && now - lastRender < 1000 / fps - 2) { onFrame && onFrame(false); return; }
    lastRender = now;
    const dt = Math.min(clock.getDelta(), 0.05);
    const time = clock.elapsedTime;
    fu.uTime.value = time;
    t += (target - t) * (1 - Math.exp(-dt * 3.2));
    speed += (Math.min(Math.abs(t - lastT) / Math.max(dt, 1e-3) * 6, 1) - speed) * (1 - Math.exp(-dt * 5));
    lastT = t;
    const ct = t * T_END;
    const p = path.getPointAt(ct);
    const ahead = path.getPointAt(Math.min(ct + 0.014, 1));
    const bob = REDUCED ? 0 : Math.sin(time * 0.6) * 0.18;
    camera.position.set(p.x, p.y + bob, p.z);
    mouseS.lerp(mouse, 1 - Math.exp(-dt * 2.5));
    right.subVectors(ahead, p).cross(up).normalize();
    look.copy(ahead).addScaledVector(right, mouseS.x * 1.6).addScaledVector(up, mouseS.y * 0.9 - 0.25);
    camera.lookAt(look);
    du.uCam.value.copy(camera.position);

    for (const n of nodes) {
      const k = 1 + Math.sin(time * 1.6 + n.st.s * 20) * 0.12;
      n.orb.scale.setScalar(5 * k + lock * 2);
      n.core.scale.setScalar(1.3 * k);
    }
    for (let i = pulses.length - 1; i >= 0; i--) {
      const q = pulses[i];
      q.u += q.v * dt;
      if (q.u >= 1) { scene.remove(q.s); pulses.splice(i, 1); continue; }
      q.s.position.copy(edgeCurve.getPointAt(q.u));
    }
    lock *= Math.exp(-dt * 1.4);
    fu.uLock.value = lock;
    fin.uniforms.uTime.value = time;
    fin.uniforms.uSpeed.value = speed;
    composer.render();
    onProgress && onProgress(t, t * T_END);
    onFrame && onFrame(true);
    if (first) { first = false; onReady && onReady(); }
  }
  requestAnimationFrame(frame);

  return {
    pulse(st) { wake(); pulse(st); },
    lock() { wake(); lock = 1; pulse(2); },
    goTo(x) { wake(); target = x; },
    wake,
    get t() { return t; },
  };
}
