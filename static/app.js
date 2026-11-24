/* 镜中我 —— 前端
   原则（见方案）：情绪判定在后端，前端只拿枚举查这张表渲染；
   图形与智能彻底解耦，这个文件坏掉也不惊动大脑。

   光球 v4「星云」：粒子是主角——
   ① 星云壳层：粒子在球面上按噪声场团簇分布（密则亮，疏则暗，星云/洋流质感）
   ② 丝缕流带：9 条随机大圆弧带，弧上有波动的亮段
   ③ 粒子旋涡：双旋臂（主角，绕竖直轴整体扫动）+ 11 条暗流环（纹理）+ 暗星云壳层 + 热核
   ④ v4.8：无球化——删内芯球/外圈光晕，全场只有粒子；核=向心聚集的粒子团，bloom 烧亮
   ⑤ v4.1「收圆」：粒子按视线轴半径渐隐（采样缺口不再啃轮廓）+ 不随自转的外缘光环，
      把轮廓钉成正圆——修「球不够圆」
   ⑥ v5「青花」：去夜池去 bloom——NormalBlending 墨粒子直接站纸上。
      vB 从「亮度」变「墨量」：密处浓墨深芯，疏处淡水边缘；情绪=不同色的墨。
      蓝图网格上用蓝图的墨画出被观测的生命，黑池不再是显影前提。 */


import * as THREE from "three";

/* ══════════ 情绪 → 视觉映射表（v5.1 青花版，所见即所得）══════════
   墨的语系：core=浓墨（密度高处显现），glow=淡水（疏处薄涂）。
   hex 即屏显值（着色器带 colorspace_fragment 输出编码）。
   行为参数（speed/breathe/turb/...）沿用 v4。 */
const EMOTIONS = {
  "平静": { core: "#092157", glow: "#95B3D4", speed: 0.45, breathe: 0.024, turb: 0.35, tight: 0.75, droop: 0.00, bright: 1.00 }, // 青花钴蓝（本店的底色）
  "喜悦": { core: "#6B3A0C", glow: "#CEAA64", speed: 1.90, breathe: 0.060, turb: 0.75, tight: 0.95, droop: 0.00, bright: 1.10 }, // 赭金墨
  "期待": { core: "#12502E", glow: "#8DC0A3", speed: 1.10, breathe: 0.046, turb: 0.55, tight: 0.85, droop: 0.00, bright: 1.05 }, // 青翠墨
  "坚定": { core: "#0E2A55", glow: "#4E74BE", speed: 0.85, breathe: 0.016, turb: 0.18, tight: 0.30, droop: 0.00, bright: 1.05 }, // 钢青，饱和深蓝，与忧伤拉开
  "困惑": { core: "#2B2244", glow: "#9A7FC0", speed: 0.95, breathe: 0.028, turb: 0.95, tight: 0.95, droop: 0.00, bright: 0.85 }, // 烟紫墨
  "忧伤": { core: "#233733", glow: "#6F948A", speed: 0.28, breathe: 0.013, turb: 0.28, tight: 0.85, droop: 0.75, bright: 0.55 }, // 青瓷灰（2026-11-23 七色裁决：忧伤离开蓝轴，转青瓷灰绿）
  "愤怒": { core: "#8C1F0C", glow: "#D49580", speed: 2.50, breathe: 0.080, turb: 1.75, tight: 1.05, droop: 0.00, bright: 1.20 }, // 朱砂墨（呼应界面印章语言）
};
const DEFAULT_EMOTION = "平静";

/* ══════════════════════ 光球 ══════════════════════ */

const stage = document.getElementById("stage");
const canvas = document.getElementById("orb");
// 双显卡 Mac：显式要独显（v4 时代 UHD 630 扛不动 bloom；v5 已删 bloom，偏好保留兜底）
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
// 1.5x 而非 2x：粒子是柔光点，1.5x 视觉无损，GPU 少画 44% 像素
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.toneMapping = THREE.NoToneMapping; // 青花色板所见即所得（v4 的 ACES 经 composer 本就未生效）

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 200);
camera.position.set(0, 3, 44);
camera.lookAt(0, 0, 0);

const R = 13.0;

/* 两套材质共享的 uniform（同一个对象引用，改一处两边生效） */
const shared = {
  uTime: { value: 0 },
  uCore: { value: new THREE.Color(EMOTIONS[DEFAULT_EMOTION].core) },
  uGlow: { value: new THREE.Color(EMOTIONS[DEFAULT_EMOTION].glow) },
  uSpeed: { value: 0.45 },
  uBright: { value: 0.9 },
  uAbsorb: { value: 0 },
  uTurb: { value: 0.45 },
  uScale: { value: 800 }, // 点大小换算系数，resize 时按画布高更新
  uRadius: { value: R }, // 球半径：粒子轮廓收圆用
  uOmega: { value: 0.5 }, // 旋涡基速（rad/s，随情绪）
};

/* v4.8：内芯球已删（用户：图里没有球，只有粒子）——核由 buildNebula 里的向心粒子团充当 */

/* 粒子材质：spin=true 含逐粒子公转旋涡（星云用）。共享 uniform 对象，情绪/呼吸/吸收全同步。 */
function nebulaMaterial(spin) {
  return new THREE.ShaderMaterial({
    uniforms: shared,
    transparent: true,
    depthWrite: false,
    blending: THREE.NormalBlending, // 青花：墨压在纸上（α 合成），不是光加进夜里
    vertexShader: /* glsl */ `
      attribute float aSeed, aBright, aSize;
      uniform float uTime, uSpeed, uAbsorb, uTurb, uScale, uRadius;
      ${spin ? `attribute vec3 aAxis;
      attribute float aOmega;
      uniform float uOmega;` : ""}
      varying float vB;
      void main() {
        vec3 p = position;
        float s = aSeed * 6.2831;
        ${spin ? `// 旋涡：逐粒子绕自身环轴公转（轴/速度建粒子时烘进 attribute）。
        // 环内粒子同轴几乎同速 → 环形不散、亮段沿环跑；壳层粒子慢速杂轴 → 星云翻涌。
        float th = uTime * uOmega * aOmega;
        float cr = cos(th), sr = sin(th);
        p = p * cr + cross(aAxis, p) * sr + aAxis * (dot(aAxis, p) * (1.0 - cr));` : ""}
        // 湍流：贴着球面轻晃（径向摆动，幅度随情绪湍流参数）
        p += normalize(p) * (
          sin(uTime * uSpeed * 1.3 + s) * 0.16 +
          sin(uTime * uSpeed * 0.7 + s * 2.7) * 0.10
        ) * uTurb;
        // 吸收：向心收拢
        p *= 1.0 - uAbsorb * 0.25;
        // 轮廓收圆：以「球心→相机」为轴的垂直距离超出球半径就渐隐。
        // 噪声采样留下的缺口只变成球内暗斑，不再啃掉外缘轮廓。
        vec4 m0 = modelMatrix * vec4(0.0, 0.0, 0.0, 1.0);
        vec3 vdir = normalize(cameraPosition - m0.xyz);
        vec3 rel = (modelMatrix * vec4(p, 1.0)).xyz - m0.xyz;
        float rPerp = length(rel - dot(rel, vdir) * vdir);
        float rad = uRadius * length(modelMatrix[0].xyz); // 模型矩阵含呼吸缩放
        float limb = 1.0 - smoothstep(rad * 0.97, rad * 1.05, rPerp);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        // 闪烁：每颗粒子有自己的呼吸
        float tw = 0.72 + 0.28 * sin(uTime * (1.2 + aSeed * 2.4) + s * 3.0);
        vB = aBright * tw * (1.0 + uAbsorb * 1.2) * limb;
        gl_PointSize = aSize * uScale / -mv.z;
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uCore, uGlow;
      uniform float uBright;
      varying float vB;
      void main() {
        float d = length(gl_PointCoord - 0.5);
        float fall = 1.0 - smoothstep(0.08, 0.5, d); // 中心实、边缘化开
        // 青花：vB 不再是「亮度」而是「墨量」——密处浓墨（uCore），疏处淡水（uGlow）
        vec3 col = mix(uGlow, uCore, clamp(vB, 0.0, 1.0));
        float a = pow(vB, 0.62) * fall * uBright * 0.78; // 0.62 次幂抬中间调（七色裁决：显色跃升，中间调较 0.8 版 +49%）
        gl_FragColor = vec4(col, a); // 非 premultiplied：NormalBlending 下 col·a 直接落在纸上
        #include <colorspace_fragment> // 线性→sRGB 输出编码：色板 hex 才是所见即所得（否则全线偏深）
      }
    `,
  });
}

/* ── 粒子星云：暗团簇壳层 + 12 条旋涡流环（陀螺仪）── */
function buildNebula(mat) {
  const COUNT = 17000;
  const SHELL = Math.floor(COUNT * 0.48); // 壳层铺满整个球（用户点名：图里是满球的），团簇当明暗纹理
  const pos = new Float32Array(COUNT * 3);
  const seed = new Float32Array(COUNT);
  const bri = new Float32Array(COUNT);
  const siz = new Float32Array(COUNT);
  const axi = new Float32Array(COUNT * 3); // 逐粒子公转轴
  const aom = new Float32Array(COUNT); // 逐粒子角速度（uOmega=1 时的 rad/s）

  // 方向噪声场：几组随机方向波叠加 → 球面上出现有机的团簇（星云/大陆感）
  const waves = [];
  for (let i = 0; i < 6; i++) {
    waves.push({
      k: new THREE.Vector3().randomDirection(),
      f: 1.1 + i * 1.05,
      ph: Math.random() * Math.PI * 2,
      amp: 1 / (1 + i * 0.6),
    });
  }
  const field = (d) => {
    let v = 0;
    for (const w of waves) v += w.amp * Math.sin(d.dot(w.k) * w.f * Math.PI + w.ph);
    return Math.max(0, v / 1.5); // 0（空域）～ ~0.8（密域）
  };

  // ① 壳层：拒绝采样，密域多留、疏域少留 → 密度即亮度。
  //    壳层粒子绕主轴慢速翻涌（各自速度略异 → 星云缓慢剪切翻涌，不散架）
  let n = 0, guard = 0;
  const d = new THREE.Vector3();
  const heroAxis = new THREE.Vector3(0.85, 0.62, 0.28).normalize();
  while (n < SHELL && guard++ < COUNT * 10) {
    d.randomDirection();
    const dens = field(d) / 0.8;
    if (Math.random() > Math.pow(dens, 0.9) * 0.55 + 0.45) continue; // 空域也保 45%：处处有粒子，密域成团
    const r = R * (0.99 + Math.pow(Math.random(), 1.8) * 0.10); // 贴壳，少量外飘（v4.1 收窄，外缘交给渐隐）
    pos[n * 3] = d.x * r; pos[n * 3 + 1] = d.y * r; pos[n * 3 + 2] = d.z * r;
    seed[n] = Math.random();
    bri[n] = 0.30 + 0.50 * dens * (0.45 + 0.55 * Math.random());
    siz[n] = Math.random() < 0.01
      ? 0.34 + Math.random() * 0.20 // 1% 的「星子」，大一点当视觉锚
      : 0.13 + 0.20 * Math.pow(Math.random(), 2.2);
    axi[n * 3] = heroAxis.x; axi[n * 3 + 1] = heroAxis.y; axi[n * 3 + 2] = heroAxis.z;
    aom[n] = 0.35 + 0.40 * Math.random();
    n++;
  }
  const shellEnd = n;

  // ①b 粒子核（v4.8）：向心聚集的粒子团，越靠心越密。
  //     v5 青花：密度即墨量，α 叠出深墨芯（bloom 时代的「烧亮」由叠层取代）。
  //     全场无实体球——核也是粒子。绕主轴慢速翻涌，活着。
  const NUCLEUS = Math.floor((COUNT - n) * 0.22);
  const dn = new THREE.Vector3();
  for (let i = 0; i < NUCLEUS && n < COUNT; i++) {
    dn.randomDirection();
    const r = R * 0.45 * Math.pow(Math.random(), 0.6); // 密度向心递增
    pos[n * 3] = dn.x * r; pos[n * 3 + 1] = dn.y * r; pos[n * 3 + 2] = dn.z * r;
    seed[n] = Math.random();
    bri[n] = 0.45 + 0.55 * Math.random() * Math.max(0, 1 - r / (R * 0.5)); // 越靠心越亮
    siz[n] = 0.07 + 0.10 * Math.random();
    axi[n * 3] = heroAxis.x; axi[n * 3 + 1] = heroAxis.y; axi[n * 3 + 2] = heroAxis.z;
    aom[n] = 0.5 + 0.5 * Math.random();
    n++;
  }
  const nucleusEnd = n;

  // ② 双旋臂（主角，参考图的核心构图）：绕斜轴 heroAxis 缠绕 2.1 圈的球面螺旋带 ×2
  //    （相差 π）。关键：旋转轴取竖直 Y ≠ 缠绕轴——绕自身缠绕轴转的螺旋会滑回自身
  //    （视觉不动），异轴公转才能让臂作为整体结构扫过球面（星系旋臂的读法）。
  //    全臂同轴几乎同速 → 刚体扫动不散架；臂心亮、臂缘暗（高斯脊）+ 沿臂亮段。
  const flowBudget = COUNT - n;
  const ARMS = Math.floor(flowBudget * 0.80); // 双臂拿走流预算 80%（占总量 ~36%），其余给暗流环
  const armAxis = new THREE.Vector3(0, 1, 0); // 公转轴：竖直
  const windU = new THREE.Vector3().randomDirection().cross(heroAxis).normalize();
  const windV = heroAxis.clone().cross(windU);
  const TURNS = 2.1;
  const armPh = Math.random() * Math.PI * 2;
  const gaussf = () => (Math.random() + Math.random() + Math.random() - 1.5) * 0.8;
  const pa = new THREE.Vector3();
  for (let i = 0; i < ARMS && n < COUNT; i++) {
    const armIdx = i % 2;
    const s = Math.random(); // 沿臂参数：0 北极侧 → 1 南极侧
    const wphi = gaussf() * 0.045; // 臂宽（纬向高斯）
    const wlam = gaussf() * 0.06; // 臂宽（经向高斯）
    const phi = 0.95 - s * 1.9 + wphi;
    const lam = armIdx * Math.PI + s * TURNS * Math.PI * 2 + armPh + wlam;
    const cf = Math.cos(phi);
    pa.copy(windU).multiplyScalar(cf * Math.cos(lam))
      .addScaledVector(windV, cf * Math.sin(lam))
      .addScaledVector(heroAxis, Math.sin(phi));
    const r = R * (1.0 + Math.random() * 0.04);
    pos[n * 3] = pa.x * r; pos[n * 3 + 1] = pa.y * r; pos[n * 3 + 2] = pa.z * r;
    seed[n] = Math.random();
    const seg = 0.5 + 0.5 * Math.sin(s * Math.PI * 2.6 + armPh * 3.1); // 沿臂亮段
    const ridge = Math.exp(-2.2 * (wphi * wphi + wlam * wlam) / (0.045 * 0.045)); // 臂脊亮缘暗
    bri[n] = (0.45 + 0.55 * seg) * (0.40 + 0.60 * ridge);
    siz[n] = Math.random() < 0.02
      ? 0.20 + Math.random() * 0.10 // 臂上少量亮星
      : 0.10 + 0.12 * Math.random();
    axi[n * 3] = armAxis.x; axi[n * 3 + 1] = armAxis.y; axi[n * 3 + 2] = armAxis.z;
    aom[n] = 0.97 + 0.06 * Math.random(); // 全臂几乎同速：刚体扫动
    n++;
  }
  const armsEnd = n;

  // ③ 暗流环（配角纹理）：11 条细环各绕自身轴流动，亮段沿环跑；整体调暗让位旋臂。
  //    环取向偏斜角（y 压缩 0.6）+ animate 的整体缓慢进动 → 背景涡流层次。
  const rings = [];
  for (let k = 0; k < 11; k++) {
    rings.push({
      axis: new THREE.Vector3(Math.random() * 2 - 1, (Math.random() * 2 - 1) * 0.6, Math.random() * 2 - 1).normalize(),
      thick: 0.02 + Math.random() * 0.03,
      wave: 2 + Math.floor(Math.random() * 3),
      speed: 0.55 + Math.random() * 0.95,
    });
  }
  for (const a of rings) {
    const u = new THREE.Vector3().randomDirection().cross(a.axis).normalize();
    a.u = u; a.v = a.axis.clone().cross(u);
    a.ph = Math.random() * Math.PI * 2;
    a.ph2 = Math.random() * Math.PI * 2;
  }
  const p = new THREE.Vector3();
  let used = 0;
  while (n < COUNT) {
    const a = rings[used % rings.length];
    used++;
    const t = Math.random() * Math.PI * 2;
    const gauss = (Math.random() + Math.random() + Math.random() - 1.5) * 0.8;
    const off = Math.sin(t * a.wave + a.ph) * a.thick + gauss * a.thick;
    p.copy(a.u).multiplyScalar(Math.cos(t))
      .addScaledVector(a.v, Math.sin(t))
      .addScaledVector(a.axis, off)
      .normalize()
      .multiplyScalar(R * (1.0 + Math.random() * 0.05));
    pos[n * 3] = p.x; pos[n * 3 + 1] = p.y; pos[n * 3 + 2] = p.z;
    seed[n] = Math.random();
    bri[n] = 0.16 + 0.40 * Math.max(0, Math.sin(t * 1.6 + a.ph2)); // 暗纹理，主角是旋臂
    siz[n] = 0.07 + 0.08 * Math.random();
    axi[n * 3] = a.axis.x; axi[n * 3 + 1] = a.axis.y; axi[n * 3 + 2] = a.axis.z;
    aom[n] = a.speed * (0.97 + 0.06 * Math.random());
    n++;
  }

  // v5 青花：NormalBlending 下缓冲序即叠加序（后写者在上）。重排分段：
  // 暗流环（垫底纹理）→ 壳层 → 旋臂 → 粒子核（浓墨芯盖顶）——
  // v4 加色混合可交换，顺序无所谓；v5 墨叠纸必须分层。
  const order = [[armsEnd, COUNT], [0, shellEnd], [nucleusEnd, armsEnd], [shellEnd, nucleusEnd]];
  const seg = (arr, stride) => {
    const out = new arr.constructor(COUNT * stride);
    let k = 0;
    for (const [s, e] of order) { out.set(arr.subarray(s * stride, e * stride), k); k += (e - s) * stride; }
    return out;
  };

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(seg(pos, 3), 3));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seg(seed, 1), 1));
  geo.setAttribute("aBright", new THREE.BufferAttribute(seg(bri, 1), 1));
  geo.setAttribute("aSize", new THREE.BufferAttribute(seg(siz, 1), 1));
  geo.setAttribute("aAxis", new THREE.BufferAttribute(seg(axi, 3), 3));
  geo.setAttribute("aOmega", new THREE.BufferAttribute(seg(aom, 1), 1));

  return new THREE.Points(geo, mat);
}

/* ── 外缘光环：钉住轮廓的正圆 ──
   相机固定，球缘那圈在屏幕上位置不变——沿「视线⊥平面」铺一圈细粒子。
   不随自转，用无旋涡材质（钉死在轮廓上），共享 uniform：情绪换色/呼吸/湍流同步。 */
function buildLimbRing(mat) {
  const COUNT = 1600;
  const pos = new Float32Array(COUNT * 3);
  const seed = new Float32Array(COUNT);
  const bri = new Float32Array(COUNT);
  const siz = new Float32Array(COUNT);
  const axis = camera.position.clone().normalize(); // 球心→相机方向
  const e1 = new THREE.Vector3(0, 1, 0).cross(axis).normalize();
  const e2 = axis.clone().cross(e1).normalize();
  const f1 = 2 + Math.random() * 2, ph1 = Math.random() * Math.PI * 2;
  const f2 = 5 + Math.random() * 3, ph2 = Math.random() * Math.PI * 2;
  const d = new THREE.Vector3();
  for (let i = 0; i < COUNT; i++) {
    const t = Math.random() * Math.PI * 2;
    const band = (Math.random() + Math.random() + Math.random() - 1.5) * 0.8 * 0.05; // 贴正圆的高斯散布
    d.copy(e1).multiplyScalar(Math.cos(t))
      .addScaledVector(e2, Math.sin(t))
      .addScaledVector(axis, band).normalize();
    const r = R * (0.995 + Math.random() * 0.012);
    pos[i * 3] = d.x * r; pos[i * 3 + 1] = d.y * r; pos[i * 3 + 2] = d.z * r;
    seed[i] = Math.random();
    const arc = 0.5 + 0.5 * Math.sin(t * f1 + ph1); // 环上亮段缓慢游走，不是死板的均匀圆
    const fine = 0.5 + 0.5 * Math.sin(t * f2 + ph2);
    bri[i] = (0.20 + 0.25 * arc) * (0.60 + 0.40 * fine); // v4.7 调成一缕轻语：只帮轮廓，不抢旋臂的戏
    siz[i] = Math.random() < 0.02
      ? 0.24 + Math.random() * 0.10 // 少量亮星
      : 0.09 + 0.09 * Math.random();
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aBright", new THREE.BufferAttribute(bri, 1));
  geo.setAttribute("aSize", new THREE.BufferAttribute(siz, 1));
  return new THREE.Points(geo, mat);
}

const particleMat = nebulaMaterial(true);
const nebula = buildNebula(particleMat);
const tilt = new THREE.Group();      // 轻微歪轴，流带不至于横平竖直
tilt.rotation.z = -0.18;
tilt.add(nebula);
scene.add(tilt);
const limbRing = buildLimbRing(nebulaMaterial(false)); // 无旋涡材质：光环钉死在轮廓，不被卷进涡流
scene.add(limbRing); // 不进 tilt：光环永远正对着视线

/* v4.8：外圈光晕（halo sprite）已删——只有粒子（用户点名）。
   v5 青花：bloom 后期管线整体删除——墨不发光，密度即深浅，渲染直出。 */

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  // gl_PointSize 单位是绘图缓冲像素：换算系数 = 缓冲高 / (2·tan(fov/2))
  shared.uScale.value = renderer.domElement.height / (2 * Math.tan(THREE.MathUtils.degToRad(45 / 2)));
}
window.addEventListener("resize", resize);
// 对话栏开合改变舷窗尺寸但不触发 window resize，用 ResizeObserver 兜底
new ResizeObserver(resize).observe(stage);
resize();

/* ── 情绪状态机：混合权重 → 目标参数 → 指数平滑过渡（≈2.5 秒）── */

const PARAM_KEYS = ["speed", "breathe", "bright", "droop", "tight", "turb"];
const current = {};
const target = {};
let targetCore = shared.uCore.value.clone();
let targetGlow = shared.uGlow.value.clone();
for (const k of PARAM_KEYS) current[k] = target[k] = EMOTIONS[DEFAULT_EMOTION][k];

function setEmotionMix(mix) {
  // mix: {情绪: 权重}。仪表读完整混合；光球说主导天气——
  // 目标 = 加权平均 与 首位情绪 按 45:55 混合（蓝系家族色相太近，纯加权会把色相锁死在蓝）
  const entries = Object.entries(mix).filter(([name]) => EMOTIONS[name]);
  if (!entries.length) return;
  const ranked = entries.slice().sort((a, b) => b[1] - a[1]).slice(0, 2); // 前二渲染：仪表读全混合，球只说前二
  const tot2 = ranked.reduce((s, [, w]) => s + w, 0);
  const coreC = new THREE.Color(0, 0, 0);
  const glowC = new THREE.Color(0, 0, 0);
  const tmp = new THREE.Color();
  for (const k of PARAM_KEYS) target[k] = 0;
  for (const [name, w] of ranked) {
    const p = EMOTIONS[name];
    const t = w / tot2;
    for (const k of PARAM_KEYS) target[k] += p[k] * t;
    coreC.add(tmp.set(p.core).multiplyScalar(t));
    glowC.add(tmp.set(p.glow).multiplyScalar(t));
  }
  targetCore = coreC;
  targetGlow = glowC;
}

const clock = new THREE.Clock();
let frameAcc = 0;
const MIN_FRAME = 1 / 40; // 限帧 40fps：氛围光球不需要 60，GPU 负载直接砍近半
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.1);
  frameAcc += dt;
  if (frameAcc < MIN_FRAME) return; // 不够一帧就跳过，动画速度用真实累计时长驱动
  const step = frameAcc;
  frameAcc = 0;
  shared.uTime.value = (shared.uTime.value + step) % 6283.19; // 1000·2π 回绕，防大角度浮点精度漂移
  // 平滑过渡：时间常数 0.9s，≈2.5s 到位。瞬间跳变看起来像 bug，不像生命。
  const f = 1 - Math.exp(-step / 0.9);
  for (const k of PARAM_KEYS) current[k] += (target[k] - current[k]) * f;
  shared.uCore.value.lerp(targetCore, f);
  shared.uGlow.value.lerp(targetGlow, f);
  shared.uSpeed.value = current.speed;
  shared.uTurb.value = 0.3 + current.turb * 0.5;
  // 旋涡：粒子绕主轴流动（刚性自转已删，着色器逐粒子公转取代它）。
  // 用户嫌快，降 ~45%：平静 ~0.37 rad/s（17 秒一圈）；忧伤 0.30；愤怒 1.23。
  shared.uOmega.value = 0.18 + current.speed * 0.42;
  // 整体缓慢进动：流环姿态绕竖直轴缓摆（陀螺感），旋涡流动之上的第二层慢运动
  nebula.rotation.y += step * (0.10 + current.speed * 0.05);
  // 呼吸：整球胀缩，光晕同步。忧伤微沉，坚定收紧，吸收时缩小提亮
  const phase = Math.sin(shared.uTime.value * current.speed);
  const breathe = 1 + current.breathe * 2.5 * phase;
  const scale = breathe * (1 - current.tight * 0.08) * (1 - shared.uAbsorb.value * 0.3);
  nebula.scale.setScalar(scale);
  limbRing.scale.setScalar(scale);
  nebula.position.y = limbRing.position.y = -current.droop * 4;
  // 呼吸同步墨量：胀时略浓、缩时略淡（v4 靠 bloom 亮度做，v5 直接调 α）
  shared.uBright.value = current.bright * (0.88 + 0.12 * phase);
  renderer.render(scene, camera);
}
animate();

/* ── 吸收动画 ── */
let absorbTween = null;
function absorb(hold) {
  // hold=true：文字被吸住（消化中）；false：释放并过渡到新情绪
  const start = shared.uAbsorb.value;
  const end = hold ? 1 : 0;
  const dur = hold ? 0.6 : 1.4;
  const t0 = performance.now();
  cancelAnimationFrame(absorbTween);
  (function step() {
    const t = Math.min((performance.now() - t0) / (dur * 1000), 1);
    const e = hold ? t * t : 1 - Math.pow(1 - t, 2);
    shared.uAbsorb.value = start + (end - start) * e;
    if (t < 1) absorbTween = requestAnimationFrame(step);
  })();
}

// 联调钩子：浏览器控制台可直接喂情绪状态（不影响正常轮询）
window.__orb = { setEmotionMix, absorb };

/* ══════════════════════ API ══════════════════════ */

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `HTTP ${res.status}`);
  return res.json();
}

/* ══════════════════════ 状态栏 + 光球情绪 ══════════════════════ */

const statusText = document.getElementById("status-text");

let lastPersonaVersion = 0; // 供日记断连核实用

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    lastPersonaVersion = s.persona.version || 0;
    document.title = `镜中我 v${s.app_version}`; // 窗口标题栏常驻版本号
    setEmotionMix(s.mix);
    const mixStr = Object.entries(s.mix).slice(0, 2)
      .map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(" / ") || "平静";
    const mind = s.persona.version ? `画像 v${s.persona.version}` : "白纸";
    statusText.textContent = `${mind} · 日记 ${s.entries} 篇 · 对话 ${s.conversations} 次 · 情绪天气：${mixStr} · v${s.app_version}`;
    // 观测台仪表（v7 壳的可选节点，缺失时静默跳过，旧页面缓存也不报错）
    const put = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    put("cap-mind", mind);
    put("cap-entries", `日记 ${s.entries}`);
    put("cap-conversations", `对话 ${s.conversations}`);
    const mixList = document.getElementById("mix-list");
    if (mixList) {
      // 差量更新（动效 #3）：不重建 DOM，存量行的 width transition 才有「前值」，换季才会流动
      const rows = Object.entries(s.mix).filter(([n]) => EMOTIONS[n]).sort((a, b) => b[1] - a[1]).slice(0, 4);
      if (!rows.length) {
        mixList.innerHTML = '<div class="mix-empty">平静</div>';
      } else {
        mixList.querySelector(".mix-empty")?.remove();
        const seen = new Set();
        for (const [name, w] of rows) {
          seen.add(name);
          const pct = `${Math.round(w * 100)}%`;
          let row = mixList.querySelector(`.mix-row[data-emotion="${name}"]`);
          if (!row) {
            row = document.createElement("div");
            row.className = "mix-row";
            row.dataset.emotion = name;
            row.innerHTML = `<span class="mix-name">${name}</span><span class="mix-bar"><i></i></span><span class="mix-val"></span>`;
            row.querySelector("i").style.width = pct; // 新行直接到位（E-Ink），不播进入动画
            mixList.appendChild(row);
          } else {
            row.querySelector("i").style.width = pct; // 存量行：改宽度 → transition 生效
          }
          row.querySelector(".mix-val").textContent = pct;
          row.classList.toggle("top", name === rows[0][0]);
        }
        for (const el of [...mixList.querySelectorAll(".mix-row")]) {
          if (!seen.has(el.dataset.emotion)) el.remove();
        }
        for (const [name] of rows) { // 移动既有节点重排（不重建，transition 不断）
          mixList.appendChild(mixList.querySelector(`.mix-row[data-emotion="${name}"]`));
        }
      }
    }
  } catch (e) {
    statusText.textContent = `连接失败：${e.message}`;
  }
}
refreshStatus();
setInterval(refreshStatus, 10000);

/* ══════════════════════ 日记 ══════════════════════ */

const journalInput = document.getElementById("journal-input");
const journalBtn = document.getElementById("journal-submit");
const digestState = document.getElementById("digest-state");
const digestCard = document.getElementById("digest-card");

journalBtn.addEventListener("click", submitJournal);
journalInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submitJournal();
});

async function submitJournal() {
  const content = journalInput.value.trim();
  if (!content || journalBtn.disabled) return;
  journalBtn.disabled = true;
  journalInput.value = "";
  digestCard.classList.add("hidden");
  digestState.classList.add("busy");
  const t0 = Date.now();
  const tick = setInterval(() => {
    digestState.textContent = `镜子正在消化……${Math.round((Date.now() - t0) / 1000)}s`;
  }, 1000);
  absorb(true); // 文字被吸入球体
  let entryId = null;
  try {
    // 接口秒回（只存原文），消化转后台——绕开 WebView 的 60 秒请求硬超时
    const r = await api("/api/journal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    });
    entryId = r.entry_id;
    for (;;) {
      await new Promise((r2) => setTimeout(r2, 3000));
      const d = await api(`/api/journal/${entryId}/digest`);
      if (d.status === "done") { showDigest(d.result); return; }
      if (d.status === "failed") { throw new Error(d.error || "未知原因"); }
      // digesting：继续等
    }
  } catch (e) {
    digestState.classList.remove("busy");
    if (entryId) {
      // 原文已安全入库，消化失败会由下一篇日记补上，不退还文字（避免重复入库）
      digestState.textContent = `消化失败（日记已入库 #${entryId}）：${e.message}`;
    } else {
      digestState.textContent = `提交失败：${e.message}`;
      journalInput.value = content; // 连原文都没存进去，退还
    }
  } finally {
    clearInterval(tick);
    journalBtn.disabled = false;
    absorb(false); // 释放，2.5 秒内过渡到新情绪
    refreshStatus();
  }
}

function showDigest(r) {
  digestState.classList.remove("busy");
  digestState.textContent = "";
  const stamp = document.getElementById("digest-emotion"); // 朱砂印章只盖情绪本身
  stamp.textContent = r.emotion;
  stamp.classList.remove("stamp-in");
  void stamp.offsetWidth; // reflow：让盖印动画每次消化都重放（动效 #1）
  stamp.classList.add("stamp-in");
  document.getElementById("digest-meta").textContent = `日记 #${r.entry_id} · ${r.word_count} 字`;
  const lines = [];
  const add = (k, arr) => { if (arr?.length) lines.push(`<div><span class="k">${k}</span>${arr.join("；")}</div>`); };
  add("愿望", r.wishes); add("状态", r.facts); add("价值", r.values);
  if (r.contradictions) lines.push(`<div class="warn"><span class="k">张力</span>镜子照见了 ${r.contradictions} 处与既有记录的矛盾</div>`);
  document.getElementById("digest-lines").innerHTML = lines.join("");
  document.getElementById("digest-persona").textContent =
    r.persona_version ? `镜中画像 → v${r.persona_version}：${r.persona_change}` : r.persona_change;
  digestCard.classList.remove("hidden");
}

/* ══════════════════════ 对话 ══════════════════════ */

const chatDrawer = document.getElementById("chat-drawer");
const chatMessages = document.getElementById("chat-messages");
const chatInput = document.getElementById("chat-input");
const chatSend = document.getElementById("chat-send");
let conversationId = Number(sessionStorage.getItem("conversation_id")) || null;

canvas.addEventListener("click", () => openDrawer("chat-drawer"));
canvas.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    openDrawer("chat-drawer");
  }
});
chatSend.addEventListener("click", sendChat);
chatInput.addEventListener("keydown", (e) => e.key === "Enter" && sendChat());

function openDrawer(id) {
  document.getElementById(id).classList.remove("hidden");
  if (id === "chat-drawer") chatInput.focus();
}

document.querySelectorAll(".close-btn").forEach((b) =>
  b.addEventListener("click", () => document.getElementById(b.dataset.close).classList.add("hidden"))
);

function addMsg(role, text, cls) {
  const div = document.createElement("div");
  div.className = `msg ${role}${cls ? " " + cls : ""}`;
  div.textContent = text;
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return div;
}

async function sendChat() {
  const content = chatInput.value.trim();
  if (!content || chatSend.disabled) return;
  chatSend.disabled = true;
  chatInput.value = "";
  addMsg("user", content);
  const thinking = addMsg("assistant", "……", "thinking");
  let replyDiv = null, parts = [];
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content, conversation_id: conversationId }),
    });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `HTTP ${res.status}`);
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const events = buf.split("\n\n");
      buf = events.pop();
      for (const ev of events) {
        if (!ev.startsWith("data: ")) continue;
        const payload = JSON.parse(ev.slice(6));
        if (payload.type === "meta") {
          conversationId = payload.conversation_id;
          sessionStorage.setItem("conversation_id", String(conversationId));
        } else if (payload.type === "delta") {
          if (!replyDiv) { thinking.remove(); replyDiv = addMsg("assistant", ""); }
          parts.push(payload.text);
          replyDiv.textContent = parts.join("");
          chatMessages.scrollTop = chatMessages.scrollHeight;
        } else if (payload.type === "error") {
          throw new Error(payload.message);
        }
      }
    }
    if (!replyDiv && parts.length === 0) thinking.remove();
  } catch (e) {
    thinking.remove();
    addMsg("assistant", `出错了：${e.message}`, "error");
  } finally {
    chatSend.disabled = false;
    chatInput.focus();
    refreshStatus();
  }
}

/* ══════════════════════ 镜中画像 ══════════════════════ */

document.getElementById("persona-btn").addEventListener("click", async () => {
  openDrawer("persona-drawer");
  const contentEl = document.getElementById("persona-content");
  const historyEl = document.getElementById("persona-history");
  try {
    const r = await api("/api/persona");
    if (r.current) {
      // 轻量 markdown：只处理章节标题，其余按原文
      contentEl.innerHTML = r.current.content
        .split("\n")
        .map((line) => line.startsWith("## ") ? `<h2>${line.slice(3)}</h2>` : line)
        .join("\n");
      historyEl.innerHTML = "<b>演变日志</b><br>" + r.history
        .map((h) => `v${h.version} · ${h.created_at} · ${h.change_summary}`)
        .join("<br>");
    } else {
      contentEl.textContent = "（白纸——还没有照进任何日记。写下第一篇，第一笔就照进来。）";
      historyEl.textContent = "";
    }
  } catch (e) {
    contentEl.textContent = `读取失败：${e.message}`;
  }
});
