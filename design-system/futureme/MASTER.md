# Design System Master File

> **LOGIC:** When building a specific page, first check `design-system/pages/[page-name].md`.
> If that file exists, its rules **override** this Master file.
> If not, strictly follow the rules below.

---

**Project:** FutureMe
**Generated:** 2026-11-19 15:12:18
**Category:** General
**Design Dials:** Variance 3/10 (Centered / Minimal) | Motion 3/10 (Subtle) | Density 4/10 (Standard)

---

## Global Rules

### Color Palette

| Role | Hex | CSS Variable |
|------|-----|--------------|
| Primary | `#92400E` | `--color-primary` |
| On Primary | `#FFFFFF` | `--color-on-primary` |
| Secondary | `#A16207` | `--color-secondary` |
| On Secondary | `#FFFFFF` | `--color-on-secondary` |
| Accent/CTA | `#6366F1` | `--color-accent` |
| On Accent/CTA | `#000000` | `--color-on-accent` |
| Background | `#FFFBEB` | `--color-background` |
| Foreground | `#0F172A` | `--color-foreground` |
| Card | `#FFFFFF` | `--color-card` |
| Card Foreground | `#0F172A` | `--color-card-foreground` |
| Muted | `#F8F3F0` | `--color-muted` |
| Muted Foreground | `#475569` | `--color-muted-foreground` |
| Border | `#F1E8E2` | `--color-border` |
| Destructive | `#DC2626` | `--color-destructive` |
| On Destructive | `#FFFFFF` | `--color-on-destructive` |
| Ring | `#92400E` | `--color-ring` |

**Color Notes:** Warm journal brown + ink violet

### Typography

- **Heading Font:** Lora
- **Body Font:** Raleway
- **Mood:** calm, wellness, health, relaxing, natural, organic
- **Google Fonts:** [Lora + Raleway](https://fonts.googleapis.com/css2?family=Lora:wght@400;500;600;700&family=Raleway:wght@300;400;500;600;700&display=swap)

**CSS Import:**
```css
@import url('https://fonts.googleapis.com/css2?family=Lora:wght@400;500;600;700&family=Raleway:wght@300;400;500;600;700&display=swap');
```

### Spacing Variables

*Density: 4/10 — Standard*

| Token | Value | Usage |
|-------|-------|-------|
| `--space-xs` | `4px` / `0.25rem` | Tight gaps |
| `--space-sm` | `8px` / `0.5rem` | Icon gaps, inline spacing |
| `--space-md` | `16px` / `1rem` | Standard padding |
| `--space-lg` | `24px` / `1.5rem` | Section padding |
| `--space-xl` | `32px` / `2rem` | Large gaps |
| `--space-2xl` | `48px` / `3rem` | Section margins |
| `--space-3xl` | `64px` / `4rem` | Hero padding |

### Shadow Depths

| Level | Value | Usage |
|-------|-------|-------|
| `--shadow-sm` | `0 1px 2px rgba(0,0,0,0.05)` | Subtle lift |
| `--shadow-md` | `0 4px 6px rgba(0,0,0,0.1)` | Cards, buttons |
| `--shadow-lg` | `0 10px 15px rgba(0,0,0,0.1)` | Modals, dropdowns |
| `--shadow-xl` | `0 20px 25px rgba(0,0,0,0.15)` | Hero images, featured cards |

---

## Component Specs

### Buttons

```css
/* Primary Button */
.btn-primary {
  background: #6366F1;
  color: #000000;
  padding: 12px 24px;
  border-radius: 8px;
  font-weight: 600;
  transition: all 200ms ease;
  cursor: pointer;
}

.btn-primary:hover {
  opacity: 0.9;
  transform: translateY(-1px);
}

/* Secondary Button */
.btn-secondary {
  background: transparent;
  color: #92400E;
  border: 2px solid #92400E;
  padding: 12px 24px;
  border-radius: 8px;
  font-weight: 600;
  transition: all 200ms ease;
  cursor: pointer;
}
```

### Cards

```css
.card {
  background: #FFFBEB;
  border-radius: 12px;
  padding: 24px;
  box-shadow: var(--shadow-md);
  transition: all 200ms ease;
  cursor: pointer;
}

.card:hover {
  box-shadow: var(--shadow-lg);
  transform: translateY(-2px);
}
```

### Inputs

```css
.input {
  padding: 12px 16px;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  font-size: 16px;
  transition: border-color 200ms ease;
}

.input:focus {
  border-color: #92400E;
  outline: none;
  box-shadow: 0 0 0 3px #92400E20;
}
```

### Modals

```css
.modal-overlay {
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
}

.modal {
  background: white;
  border-radius: 16px;
  padding: 32px;
  box-shadow: var(--shadow-xl);
  max-width: 500px;
  width: 90%;
}
```

---

## Style Guidelines

**Style:** Minimalism & Swiss Style

**Keywords:** Clean, simple, spacious, functional, white space, high contrast, geometric, sans-serif, grid-based, essential

**Best For:** Enterprise apps, dashboards, documentation sites, SaaS platforms, professional tools

**Key Effects:** Subtle hover (200-250ms), smooth transitions, sharp shadows if any, clear type hierarchy, fast loading

### Page Pattern

**Pattern Name:** Hero + Features + CTA

- **Conversion Strategy:** Deep CTA placement. For CTA label text, verify at least 4.5:1 against the button fill; use 7:1 only when the product explicitly targets AAA normal-text contrast. Keep focus and component boundaries independently visible. Disable hero parallax under reduced motion and render its static final state.
- **CTA Placement:** Hero (sticky) + Bottom
- **Section Order:** Hero with headline/image > Value prop > Key features (3-5) > CTA section > Footer

---

## Motion

**Scroll Reveal** (Subtle) — Trigger: scroll (viewport enter) | Duration: 300-400ms | Easing: `power1.out`

```js
gsap.from(el, { opacity: 0, y: 12, duration: 0.35, ease: 'power1.out', scrollTrigger: { trigger: el, start: 'top 90%', toggleActions: 'play none none reverse' } });
```

**Framework notes:** Requires the ScrollTrigger plugin registered once via gsap.registerPlugin(ScrollTrigger); Use matchMedia('(prefers-reduced-motion: reduce)') to skip non-essential motion and render the final state immediately

- ✅ Keep the y offset small (8-16px) so it reads as a fade, not a slide
- ❌ Don't reveal below-the-fold content needed for SEO/crawlers as invisible-by-default without a no-JS fallback
- ⚡ toggleActions 'play none none reverse' avoids re-triggering on every scroll direction change

---

## Anti-Patterns (Do NOT Use)


### Additional Forbidden Patterns

- ❌ **Emojis as icons** — Use SVG icons (Heroicons, Lucide, Simple Icons)
- ❌ **Missing cursor:pointer** — All clickable elements must have cursor:pointer
- ❌ **Layout-shifting hovers** — Avoid scale transforms that shift layout
- ❌ **Low contrast text** — Maintain 4.5:1 minimum contrast ratio
- ❌ **Instant state changes** — Always use transitions (150-300ms)
- ❌ **Invisible focus states** — Focus states must be visible for a11y

---

## Pre-Delivery Checklist

Before delivering any UI code, verify:

- [ ] No emojis used as icons (use SVG instead)
- [ ] All icons from consistent icon set (Heroicons/Lucide)
- [ ] `cursor-pointer` on all clickable elements
- [ ] Hover states with smooth transitions (150-300ms)
- [ ] Light mode: text contrast 4.5:1 minimum
- [ ] Focus states visible for keyboard navigation
- [ ] `prefers-reduced-motion` respected
- [ ] Responsive: 375px, 768px, 1024px, 1440px
- [ ] No content hidden behind fixed navbars
- [ ] No horizontal scroll on mobile

---

## Overrides —— 用户裁决（优先级高于上方生成内容，2026-11-19）

以下决策经过实机验收，后续会话不得回退：

1. **单强调色朱砂 `#C9401A`**（印章语言）。拒绝生成建议的第二强调色（墨紫 #6366F1）与暖棕主色——双色会稀释印章的唯一性。
2. **系统字体栈**（PingFang SC + ui-monospace/Menlo）。拒绝 Lora/Raleway：桌面 Tauri 应用不引 CDN（three.js 已本地化同理），且界面以中文为主。
3. **光球不被框住**（用户原话「我想这个球是灵动的」）：无刻度环/无舷窗/无角注，画布不裁形。（2026-11-19 晚改判：深色区也不要了——见第 8 条青花裁决）
4. **转场快而干脆**（E-Ink/Paper 风格条目）：入场 ≤0.4s，不用弹性曲线；呼吸类循环动画仅保留夜池一处。
5. **对比度修正**：--ink-dim 4.6:1（正文级小字），--ink-faint 3.0:1（仅占位/装饰）。
6. 粒子数 17000 为 v4.8 验收值，40fps 限帧——three.js 指南的 3000 基线面向移动端，不适用。
7. **红字分两档**（2026-11-19 实测修正，用户批准）：小号红字（≤15px）一律 `--red-deep #B03512`——原朱砂 `#C9401A` 在纸/卡片底上仅 3.8–4.4:1，过不了 AA 文本线；红-深实测 ≥4.7:1。原朱砂保留给图形层（边框、印章框、进度条、按钮底、焦点环），图形 3:1 即达标。
8. **v5「青花球」（2026-11-19 当天两连裁的终裁；v5.1 对抗审查后加固）**：同日先裁「夜池维持原样」，用户看完去黑/淡蓝实测演示后改判——**夜池删除，光球改为青花墨粒子直接站纸上**。技术契约：`NormalBlending`（墨压纸，非加色光）；vB=墨量（密处浓墨 core、疏处淡水 glow），α=`pow(vB,0.8)·fall·uBright·0.65`（0.8 次幂抬中间调保存在感）；bloom/composer 整条后期管线删除；呼吸-亮度耦合由 `uBright × (0.88+0.12·phase)` 承担；**着色器必须带 `#include <colorspace_fragment>` 输出编码**（v5.1 修正：three r170 色彩管理会把 hex 线性化，缺编码则全线偏深——色板 hex 已重写为屏显值，真·所见即所得）；**粒子缓冲序=叠加序**（v5.1 修正：暗流环→壳层→旋臂→粒子核，淡环垫底浓芯盖顶）。七情绪墨语系（hex=屏显值）：平静=青花钴蓝 `#092157/#95B3D4`、愤怒=朱砂墨 `#8C1F0C`（呼应印章）、喜悦=赭金 `#6B3A0C`、期待=青翠 `#12502E`、坚定=钢青 `#0F2E52`、困惑=烟紫 `#251F3B`、忧伤=黛蓝 `#263A55`（bright 0.55=褪成水痕）。历史变体截图存 `pool-*.png`，实机验证存 `qinghua-*.png`。**不要再给球加回任何暗底/光晕/bloom——那是 v4 的显影体系，v5 是墨的体系；也不要删 colorspace_fragment——删了全色板瞬间偏深一档。**

9. **v5.2「七色」（2026-11-23 用户裁决，原话「不一定要都是一个色」；两轮像素量化 + 三行终审对比后定稿）**：取代第 8 条的七情绪 hex 与显色系数（第 8 条的结构铁律——colorspace_fragment、粒子叠加序、禁 bloom/暗底——继续有效）。三项变更：① 混合改**前二渲染**（setEmotionMix 只取权重前二重归一化，仪表仍读完整混合态）；② 色板转国画颜料语系（浓墨核/淡墨层）：平静=花青 `#092157/#95B3D4`（锚不动）、坚定=石青 `#0E2A55/#4E74BE`、忧伤=青瓷灰 `#233733/#6F948A`（离开蓝轴）、困惑=烟紫 `#2B2244/#9A7FC0`、愤怒=朱砂 `#8C1F0C/#D49580`、喜悦=赭金 `#6B3A0C/#CEAA64`、期待=石绿 `#12502E/#8DC0A3`；③ 显色曲线 `pow(vB,0.62)·fall·uBright·0.78`（原 0.8/0.65；中间调约 +49%，观感从淡水转浓墨宣纸——用户接受）。**铁律：别把忧伤/坚定/困惑改回蓝系家族**——两轮像素量化证明四蓝加权后色相锁死、区分度归零。证据：`design-system/.verify/palette/`（spectrum.png 七色全谱、final.png 三行终审）。
