// Generated from templates/landing_home.html by site/build.py. Do not hand-edit.
const HTML = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FiroGate CE: Open-source payment gateway for FIRO</title>
<meta name="description" content="Accept FIRO on your own server. Open-source, self-hosted and non-custodial.">
<link rel="icon" href="/favicon.ico?v=d408eeb1d9">
<link rel="preload" href="/fonts/inter-latin-400-normal.woff2?v=8909904ab6" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/inter-latin-800-normal.woff2?v=a7d0a50f15" as="font" type="font/woff2" crossorigin>
<style>
  @font-face { font-family: "Inter"; font-weight: 400; font-display: swap; src: url("/fonts/inter-latin-400-normal.woff2?v=8909904ab6") format("woff2"); }
  @font-face { font-family: "Inter"; font-weight: 500; font-display: swap; src: url("/fonts/inter-latin-500-normal.woff2?v=f3779f1efc") format("woff2"); }
  @font-face { font-family: "Inter"; font-weight: 600; font-display: swap; src: url("/fonts/inter-latin-600-normal.woff2?v=f9a06e79cd") format("woff2"); }
  @font-face { font-family: "Inter"; font-weight: 700; font-display: swap; src: url("/fonts/inter-latin-700-normal.woff2?v=6f56409fd3") format("woff2"); }
  @font-face { font-family: "Inter"; font-weight: 800; font-display: swap; src: url("/fonts/inter-latin-800-normal.woff2?v=a7d0a50f15") format("woff2"); }
  @font-face { font-family: "JetBrains Mono"; font-weight: 400; font-display: swap; src: url("/fonts/jetbrains-mono-latin-400-normal.woff2?v=14425ba9c6") format("woff2"); }

  :root {
    --logo-cut: #F4F7F7;
    --brand: #00A2A7;
    --brand-2: #2CC8CD;
    --brand-ink: #04191A;
    --bg: #0A0C0D;
    --surface: #121617;
    --surface-2: #1A1F21;
    --border: rgba(255, 255, 255, .08);
    --border-2: rgba(255, 255, 255, .14);
    --text: #F4F7F7;
    --text-2: #B9C2C4;
    --text-3: #7D888B;
    --accent: var(--brand-2);
    --font: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    --mono: "JetBrains Mono", ui-monospace, Consolas, Menlo, monospace;
    --r: 14px;
    --ease: cubic-bezier(.22, 1, .36, 1);
  }
  [data-theme="light"] {
    --logo-cut: #0B1314;
    --bg: #F6F8F8;
    --surface: #FFFFFF;
    --surface-2: #EEF2F2;
    --border: rgba(10, 20, 22, .09);
    --border-2: rgba(10, 20, 22, .16);
    --text: #0B1314;
    --text-2: #3A4648;
    --text-3: #6A7679;
    --accent: #007E83;
    --brand-ink: #FFFFFF;
  }

  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; -webkit-text-size-adjust: 100%; }
  body { margin: 0; background: var(--bg); color: var(--text); font-family: var(--font); font-size: 16px; line-height: 1.5; -webkit-font-smoothing: antialiased; overflow-x: hidden; }
  img { display: block; max-width: 100%; height: auto; }
  a { color: inherit; text-decoration: none; }
  ::selection { background: var(--brand); color: #fff; }
  :focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; border-radius: 6px; }
  .skip { position: absolute; left: -999px; top: 8px; background: var(--brand); color: #fff; padding: 8px 12px; border-radius: 8px; z-index: 100; }
  .skip:focus { left: 8px; }

  .wrap { width: 100%; max-width: 1160px; margin: 0 auto; padding: 0 20px; }
  .only-light { display: none !important; }
  [data-theme="light"] .only-light { display: block !important; }
  [data-theme="light"] .only-dark { display: none !important; }

  .nav { position: sticky; top: 0; z-index: 50; background: var(--bg); border-bottom: 1px solid var(--border); }
  .nav-in { display: flex; align-items: center; gap: 24px; height: 64px; }
  .brand { display: inline-flex; align-items: center; gap: 10px; font-weight: 800; font-size: 1.05rem; letter-spacing: -.01em; }
  .brand-mark { width: 28px; height: 28px; display: inline-flex; }
  .brand-mark svg { width: 100%; height: 100%; }
  .brand b { color: var(--accent); font-weight: 800; }
  .nav-links { display: flex; gap: 4px; margin-inline-start: 12px; }
  .nav-links a { padding: 8px 12px; border-radius: 10px; font-size: .9rem; font-weight: 500; color: var(--text-2); transition: color .15s, background .15s; }
  .nav-links a:hover { color: var(--text); background: var(--surface-2); }
  .nav-end { margin-inline-start: auto; display: flex; align-items: center; gap: 8px; }
  .icon-btn { width: 40px; height: 40px; display: inline-grid; place-items: center; border-radius: 12px; border: 1px solid var(--border); background: var(--surface); color: var(--text-2); cursor: pointer; transition: color .15s, border-color .15s; }
  .icon-btn:hover { color: var(--text); border-color: var(--border-2); }
  .icon-btn svg { width: 18px; height: 18px; }
  .sun { display: none; }
  [data-theme="light"] .sun { display: block; }
  [data-theme="light"] .moon { display: none; }
  .menu-btn { display: none; }

  .btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; height: 46px; padding: 0 20px; border-radius: 12px; font-weight: 600; font-size: .95rem; border: 1px solid transparent; cursor: pointer; transition: background .15s, border-color .15s, color .15s; white-space: nowrap; }
  .btn svg { width: 18px; height: 18px; }
  .btn-main { background: var(--brand); color: #fff; }
  .btn-main:hover { background: #008C91; }
  .btn-line { border-color: var(--border-2); color: var(--text); background: var(--surface); }
  .btn-line:hover { border-color: var(--text-3); }
  .btn-sm { height: 40px; padding: 0 14px; font-size: .88rem; }

  .hero { padding: 72px 0 0; text-align: center; }
  .tag { display: inline-flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 20px; border: 1px solid var(--border-2); font-size: .8rem; font-weight: 600; color: var(--text-2); }
  .tag i { width: 7px; height: 7px; border-radius: 50%; background: var(--brand); }
  .hero h1 { margin: 22px auto 16px; max-width: 780px; font-size: clamp(2.3rem, 6vw, 4.2rem); line-height: 1.04; letter-spacing: -.035em; font-weight: 800; }
  .hero h1 em { font-style: normal; color: #EF4444; }
  .hero p { margin: 0 auto; max-width: 520px; font-size: clamp(1rem, 1.6vw, 1.15rem); color: var(--text-2); }
  .hero-cta { display: flex; justify-content: center; gap: 10px; margin-top: 30px; flex-wrap: wrap; }

  .stage { position: relative; margin: 56px auto 0; max-width: 1080px; padding-bottom: 40px; }
  .frame { border: 1px solid var(--border-2); border-radius: 16px; background: var(--surface); overflow: hidden; }
  .frame-bar { display: flex; align-items: center; gap: 6px; height: 34px; padding: 0 14px; border-bottom: 1px solid var(--border); }
  .frame-bar span { width: 9px; height: 9px; border-radius: 50%; background: var(--border-2); }
  .frame-bar code { margin-inline-start: 12px; font: 400 .72rem var(--mono); color: var(--text-3); }
  .phone { border: 1px solid var(--border-2); border-radius: 28px; background: #000; padding: 2px; overflow: hidden; }
  .phone img { border-radius: 22px; width: 100%; aspect-ratio: 390 / 740; object-fit: cover; object-position: top; }
  .stage .phone { position: absolute; right: -14px; bottom: 0; width: 22%; min-width: 150px; }
  .row .frame { border: 1px solid var(--border-2); border-radius: 18px; background: var(--surface); overflow: hidden;}
  .row .frame img { display: block; width: 100%; height: auto;}
  .facts { display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); margin-top: 40px; }
  .fact { padding: 26px 20px; text-align: center; }
  .fact + .fact { border-inline-start: 1px solid var(--border); }
  .fact b { display: block; font-size: clamp(1.4rem, 3vw, 2rem); font-weight: 800; letter-spacing: -.02em; }
  .fact span { font-size: .9rem; color: var(--text-3); }

  section { padding: 96px 0; }
  .head { max-width: 640px; margin-bottom: 44px; }
  .head.c { margin-inline: auto; text-align: center; }
  .kicker { font: 600 .78rem var(--mono); color: var(--accent); letter-spacing: .04em; }
  h2 { margin: 10px 0 12px; font-size: clamp(1.8rem, 4vw, 2.8rem); line-height: 1.08; letter-spacing: -.03em; font-weight: 800; }
  .head p { margin: 0; color: var(--text-2); font-size: 1.05rem; }

  .styles { display: flex; gap: 18px; justify-content: center; }
  .styles figure { margin: 0; flex: 0 1 200px; }
  .styles figcaption { margin-top: 12px; text-align: center; font-size: .86rem; font-weight: 600; color: var(--text-2); }

  .rows { display: grid; gap: 88px; }
  .row { display: grid; grid-template-columns: 1fr 1.35fr; gap: 56px; align-items: center; }
  .row.flip { grid-template-columns: 1.35fr 1fr; }
  .row.flip .copy { order: 2; }
  .row h3 { margin: 10px 0 10px; font-size: clamp(1.5rem, 3vw, 2.1rem); line-height: 1.1; letter-spacing: -.025em; font-weight: 800; }
  .row p { margin: 0; color: var(--text-2); font-size: 1.05rem; max-width: 380px; }
  .row .phone { width: 240px; margin: 0 auto; }

  .list { display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid var(--border); }
  .list li { list-style: none; display: flex; align-items: center; gap: 12px; padding: 18px 4px; border-bottom: 1px solid var(--border); font-weight: 600; font-size: .98rem; }
  .list li svg { width: 18px; height: 18px; flex-shrink: 0; color: var(--accent); }
  .list { margin: 0; padding: 0; column-gap: 32px; }

  .dev { display: grid; grid-template-columns: 1fr 1.2fr; gap: 56px; align-items: center; }
  .dev .head { margin: 0; }
  .dev-links { display: flex; gap: 10px; margin-top: 26px; flex-wrap: wrap; }
  .term { border: 1px solid var(--border-2); border-radius: 16px; background: #0B0F10; overflow: hidden; }
  [data-theme="light"] .term { background: #0F1516; }
  .term-bar { display: flex; align-items: center; justify-content: space-between; height: 44px; padding: 0 10px 0 16px; border-bottom: 1px solid rgba(255,255,255,.08); font: 400 .74rem var(--mono); color: #7D888B; }
  .copy-btn { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 10px; border-radius: 8px; border: 1px solid rgba(255,255,255,.14); background: none; color: #B9C2C4; font: 600 .76rem var(--font); cursor: pointer; }
  .copy-btn:hover { color: #fff; }
  .copy-btn svg { width: 14px; height: 14px; }
  .term pre { margin: 0; padding: 20px; overflow-x: auto; font: 400 .86rem/1.8 var(--mono); color: #E6EEEE; }
  .term .c { color: #66777A; }
  .term .k { color: #2CC8CD; }

  .more { display: flex; justify-content: center; margin-top: 30px; }
  .cta { text-align: center; padding: 88px 0; border-top: 1px solid var(--border); }
  .cta h2 { margin-top: 0; }

  footer { border-top: 1px solid var(--border); padding: 36px 0 44px; font-size: .9rem; color: var(--text-2); }
  .foot { display: flex; align-items: center; justify-content: space-between; gap: 20px; flex-wrap: wrap; }
  .foot nav { display: flex; gap: 20px; flex-wrap: wrap; }
  .foot nav a { color: var(--text); opacity: 1; font-weight: 500; }
  .foot nav a:hover { color: var(--accent); }
  .tip { display: inline-flex; align-items: center; gap: 8px; }
  .tip code { font: 400 .84rem var(--mono); color: var(--text); padding: 6px 10px; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); }
  .tip button { width: 32px; height: 32px; }
  .tip button svg { width: 15px; height: 15px; }

  .sheet-bg { position: fixed; inset: 0; z-index: 60; background: rgba(0,0,0,.55); opacity: 0; transition: opacity .2s; }
  .sheet-bg.on { opacity: 1; }
  .sheet { position: fixed; top: 0; bottom: 0; right: 0; z-index: 61; width: min(300px, 86vw); background: var(--surface); border-inline-start: 1px solid var(--border); padding: 18px; transform: translateX(100%); transition: transform .25s var(--ease); display: flex; flex-direction: column; gap: 6px; }
  .sheet.on { transform: none; }
  .sheet a:not(.btn) { padding: 14px 12px; border-radius: 12px; font-weight: 600; }
  .sheet a:not(.btn):hover { background: var(--surface-2); }
  .sheet .icon-btn { align-self: flex-end; margin-bottom: 8px; }
  .sheet .btn { margin-top: auto; }

  .rv { opacity: 0; transform: translateY(16px); transition: opacity .6s var(--ease), transform .6s var(--ease); }
  .rv.in { opacity: 1; transform: none; }
  html:not(.js) .rv { opacity: 1; transform: none; }

  @media (max-width: 900px) {
    .nav-links, .nav-end .btn { display: none; }
    .menu-btn { display: inline-grid; }
    .row, .row.flip, .dev { grid-template-columns: 1fr; gap: 28px; }
    .row.flip .copy { order: 0; }
    .row p { max-width: none; }
    .list { grid-template-columns: 1fr 1fr; }
    .styles { justify-content: flex-start; overflow-x: auto; scroll-snap-type: x mandatory; padding-bottom: 8px; margin-inline: -20px; padding-inline: 20px; scrollbar-width: none; }
    .styles::-webkit-scrollbar { display: none; }
    .styles figure { flex: 0 0 168px; scroll-snap-align: start; }
    section { padding: 72px 0; }
  }
  @media (max-width: 600px) {
    .hero { padding-top: 48px; }
    .hero-cta .btn { flex: 1 1 100%; }
    .stage { margin-top: 40px; padding-bottom: 28px; }
    .stage .phone { width: 34%; min-width: 0; right: -6px; border-radius: 20px; padding: 4px; }
    .stage .phone img { border-radius: 16px; }
    .frame-bar { height: 26px; }
    .frame-bar code { display: none; }
    .fact { padding: 18px 8px; }
    .fact span { font-size: .8rem; }
    .row .phone { width: 200px; }
    .list { grid-template-columns: 1fr; }
    .foot { flex-direction: column; align-items: flex-start; }
  }
  @media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; }
    .rv { opacity: 1; transform: none; transition: none; }
    .sheet, .sheet-bg { transition: none; }
  }

  .row > .copy {
      position: relative;
      isolation: isolate;
      padding: 28px 30px;
  }
  .row > .copy::before {
      content: "";
      position: absolute;
      inset: 0;
      z-index: -1;
      background: #EF4444;
      clip-path: polygon(
          5% 0,
          95% 0,
          100% 50%,
          95% 100%,
          5% 100%,
          0 50%
      );
  }
  .row > .copy .kicker,
  .row > .copy h3,
  .row > .copy p {
      background: transparent;
      padding: 0;
      border: none;
      border-radius: 0;
  }
  .row > .copy .kicker {
      color: #aeb9bb;
  }
  .row > .copy h3 {
      color: #f5f7f7;
  }
  .row > .copy p {
      color: #b8c0c2;
  }

  @font-face { font-family: "Outfit"; font-weight: 100 900; font-display: swap; src: url("/fonts/gf-outfit-300.woff2?v=6c18d579fd") format("woff2"); }
  :root { --font-d: "Outfit", "Inter", -apple-system, "Segoe UI", sans-serif; --surface-2: #191E20; --ink: #031517; }
  [data-theme="light"] { --surface-2: #E9EDED; --bg: #F1F3F3; --logo-cut: #0B1314; }
  h1, h2, h3, .brand, .fact b { font-family: var(--font-d); }
  h2, .row h3 { font-weight: 600; }
  .brand { font-size: 1.3rem; font-weight: 700; letter-spacing: -.03em; }
  .brand b { font-weight: 700; }
  .nav { border-bottom: 0; }
  .nav-in { height: 72px; }
  .icon-btn { border: 0; background: var(--surface); }
  .icon-btn:hover { background: var(--surface-2); }
  .btn { border: 0; }
  .btn-main { background: var(--brand); color: var(--ink); }
  .btn-main:hover { background: var(--brand-2); }
  .btn-line { border: 0; background: var(--surface-2); color: var(--text); }
  .btn-line:hover { background: var(--border-2); }
  .hero { padding: 40px 0 0; text-align: start; overflow: hidden; }
  .hero-in { position: relative; display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, .9fr); align-items: center; gap: 20px; min-height: 520px; }
  .hero-copy { position: relative; z-index: 1; }
  .tag { border: 0; padding: 0; font-size: .92rem; font-weight: 500; }
  .hero h1 { margin: 18px 0 18px; max-width: 640px; font-size: clamp(2.6rem, 6vw, 4.9rem); line-height: 1; letter-spacing: -.045em; font-weight: 600; }
  .hero p { margin: 0; max-width: 460px; font-size: clamp(1.02rem, 1.6vw, 1.2rem); }
  .hero-cta { justify-content: flex-start; margin-top: 32px; }
  .globe { display: block; color: var(--accent); pointer-events: none; }
  .hero-in .globe { justify-self: end; width: 660px; height: 660px; margin-inline-end: -200px; --globe-hop: #FFFFFF; }
  [data-theme="light"] .hero-in .globe { --globe-hop: #0B1314; }
  .stage { margin-top: 28px; }
  .frame { border: 0; border-radius: 18px; }
  .facts { gap: 0; margin-top: 36px; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); }
  .fact { padding: 26px 0; text-align: start; }
  .fact + .fact { border-inline-start: 1px solid var(--border); padding-inline-start: 32px; }
  .fact b { font-size: clamp(1.9rem, 4vw, 2.7rem); font-weight: 600; letter-spacing: -.03em; line-height: 1.1; }
  .fact span { font-size: .95rem; color: var(--text-2); }
  .kicker { font: 500 .92rem var(--font); letter-spacing: 0; color: var(--text-3); }
  .head.c { margin-inline: 0; text-align: start; }
  .head { margin-bottom: 40px; }
  .styles { justify-content: space-between; }
  .styles figure { flex: 1 1 0; max-width: 210px; }
  .more { justify-content: flex-start; }
  .list li { font-weight: 500; }
  .term { border: 0; border-radius: 18px; }
  .copy-btn { border: 0; background: rgba(255,255,255,.08); }
  .cta { border-top: 0; padding: 0 0 96px; text-align: start; }
  .cta-tile { position: relative; overflow: hidden; isolation: isolate; border-radius: 28px; padding: 64px 56px; background: var(--brand); color: var(--ink); }
  .cta-tile > * { position: relative; z-index: 1; }
  .cta-tile h2 { margin: 0 0 26px; max-width: 520px; color: var(--ink); font-size: clamp(2rem, 4.6vw, 3.4rem); }
  .cta-tile .hero-cta { margin-top: 0; }
  .cta-tile .btn-main { background: var(--ink); color: #fff; }
  .cta-tile .btn-main:hover { background: #0B2A2D; }
  .cta-tile .btn-line { background: rgba(189, 221, 224, 0.14); color: var(--ink); }
  .cta-tile .btn-line:hover { background: rgba(3,21,23,.22); }
  .cta-tile .globe { position: absolute; z-index: 0; top: 50%; inset-inline-end: -110px; transform: translateY(-50%); width: 520px; height: 520px; color: var(--ink); opacity: .32; }
  footer { border-top: 0; }
  .tip code { border: 0; background: var(--surface); }
  .sheet { border: 0; }
  @media (max-width: 900px) {
    .hero-in { grid-template-columns: minmax(0, 1fr); min-height: 0; padding-top: 28px; padding-bottom: 8px; }
    .hero-in .globe { position: absolute; z-index: 0; top: -60px; inset-inline-end: -250px; width: 460px; height: 460px; margin: 0; opacity: .45; }
    .cta-tile { padding: 44px 26px; border-radius: 22px; }
    .cta-tile .globe { width: 380px; height: 380px; inset-inline-end: -190px; opacity: .24; }
    .styles { justify-content: flex-start; }
    .styles figure { flex: 0 0 168px; max-width: none; }
  }
  @media (max-width: 600px) {
    .hero { padding-top: 12px; }
    .fact { padding: 18px 0; }
    .fact + .fact { padding-inline-start: 16px; }
    .cta { padding-bottom: 64px; }
  }

  /* pixel/clear-corner pass (keeps layout/content intact) */
  :root { --card-red: #EF4444; --inkline: rgba(255,255,255,.14); }
  [data-theme="light"] { --inkline: rgba(10,20,22,.16); }
  .brand b, .hero h1 em { color: var(--card-red); }
  .tag i { background: var(--card-red); border-radius: 0; }
  .btn, .icon-btn, .frame, .row .frame, .phone, .phone img, .term, .copy-btn, .sheet, .tip code, .cta-tile, .menu-btn {
    border-radius: 0 !important;
  }
  .btn, .icon-btn, .copy-btn { border: 2px solid var(--inkline) !important; box-shadow: 3px 3px 0 rgba(0,0,0,.12); }
  .btn-main { background: var(--brand); color: var(--ink); border-color: #031517 !important; }
  .btn-main:hover { background: var(--brand-2); }
  .btn-line { background: var(--surface-2); }
  .frame, .row .frame, .phone, .term, .sheet { border: 2px solid var(--border-2) !important; box-shadow: 4px 4px 0 rgba(0,0,0,.10); }
  .frame-bar span { border-radius: 0; background: var(--card-red); opacity: .85; }
  .frame-bar span:nth-child(2) { background: #e5b84c; }
  .frame-bar span:nth-child(3) { background: var(--brand); }
  .fact b { color: var(--text); }
  .row > .copy::before { background: var(--card-red); box-shadow: 4px 4px 0 rgba(0,0,0,.12); }
  .kicker { font-family: var(--mono); text-transform: uppercase; letter-spacing: .06em; font-size: .76rem; }
  .nav-links a { border-radius: 0; }
  .nav-links a:hover { background: var(--surface-2); box-shadow: inset 0 -2px 0 var(--card-red); }
  .cta-tile { border: 3px solid #031517; box-shadow: 6px 6px 0 rgba(0,0,0,.16); }
  .cta-tile .btn-line { border-color: rgba(3,21,23,.35) !important; }
  @media (max-width: 900px) {
    .hero-in .globe { opacity: .28; }
  }
</style>
<script>document.documentElement.className = 'js';</script>
</head>
<body data-theme="dark">
<a href="#main" class="skip">Skip to content</a>

<header class="nav">
  <div class="wrap nav-in">
    <a href="#main" class="brand" aria-label="FiroGate home">
      <span class="brand-mark"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" aria-hidden="true">
  <defs>
    <linearGradient id="paint0_linear_101_38" x1="21.83" x2="21.83" y1="4.814" y2="47.42" gradientTransform="scale(6.4)" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FD1A20" offset="0"/>
      <stop stop-color="#FD1A20" offset=".4844"/>
      <stop stop-color="#FD0B10" offset="1"/>
    </linearGradient>
    <linearGradient id="paint1_linear_101_38" x1="45.01" x2="63.62" y1="38.48" y2="67.64" gradientTransform="scale(6.4)" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FD1A20" offset="0"/>
      <stop stop-color="#FD1419" offset=".5677"/>
      <stop stop-color="#DB0A16" offset=".8594"/>
    </linearGradient>
  </defs>
  <path d="m435.7 108.9c-42.43-48.96-104.4-78.02-171.1-78.02-125.7 0-234.8 106.6-234.8 235.5 0 13.38 1.088 26.11 3.072 37.18 14.59-31.36 37.38-60.99 61.76-85.44l60.8-60.93c30.91-31.36 70.53-48.26 109.1-48.26h171.1z" fill="url(#paint0_linear_101_38)"/>
  <path d="m480.6 246.3h-150.8c-6.592 0-12.86 2.688-17.47 7.488l-44.86 46.59 123.7 0.96c-22.85 59.46-79.55 96.32-137 96.32l-166-0.384c43.39 49.22 106.1 75.84 167.6 75.84 133.6 0 225.8-112.6 224.8-226.8z" fill="url(#paint1_linear_101_38)"/>
  <path d="m477.9 147.1h-209c-8.448 0-16.58 3.392-22.59 9.408l-133.9 137.9c-2.304 2.304-0.704 6.016 2.496 6.016h66.69c7.744 0 15.17-3.072 20.61-8.576l79.94-81.92c5.12-5.12 12.1-7.744 19.33-7.744h118.3c8.192 0 16.06-3.2 21.89-8.96l38.66-40.13c2.368-2.24 0.768-5.952-2.432-5.952z" fill="var(--logo-cut, #FFFFFF)" opacity="1"/>
  <path d="m243.8 317.4h-163.1c-6.912 0-13.5 2.752-18.37 7.68l-32.77 34.37c-2.304 2.304-0.704 5.952 2.56 5.952h160.3c6.848 0 13.44-2.688 18.3-7.616l35.01-34.94c2.176-1.92 0.896-5.44-1.92-5.44z" fill="var(--logo-cut, #FFFFFF)" opacity="1"/>
</svg></span>
      <span><b>Firo</b>Gate</span>
    </a>
    <nav class="nav-links" aria-label="Primary">
      <a href="#product">Product</a>
      <a href="#checkout">Checkout</a>
      <a href="#features">Features</a>
      <a href="#install">Install</a>
    </nav>
    <div class="nav-end">
      <button class="icon-btn" id="themeToggle" type="button" aria-label="Switch theme">
        <svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5Z"/></svg>
        <svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2.5M12 19.5V22M4.2 4.2l1.8 1.8M18 18l1.8 1.8M2 12h2.5M19.5 12H22M4.2 19.8 6 18M18 6l1.8-1.8"/></svg>
      </button>
      <a class="btn btn-line btn-sm" href="https://demo.firogate.com" target="_blank" rel="noopener">Live demo</a>
      <a class="btn btn-line btn-sm" href="https://github.com/firogate/firogate-ce" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.48 2 2 6.58 2 12.2c0 4.5 2.87 8.32 6.84 9.67.5.1.68-.22.68-.5 0-.24-.01-1.04-.01-1.88-2.78.61-3.37-1.2-3.37-1.2-.46-1.18-1.11-1.5-1.11-1.5-.9-.63.07-.62.07-.62 1 .07 1.53 1.05 1.53 1.05.89 1.55 2.34 1.1 2.91.84.09-.66.35-1.1.63-1.35-2.22-.26-4.56-1.14-4.56-5.07 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.31.1-2.72 0 0 .84-.28 2.75 1.05a9.3 9.3 0 0 1 5 0c1.91-1.33 2.75-1.05 2.75-1.05.55 1.41.2 2.46.1 2.72.64.72 1.03 1.63 1.03 2.75 0 3.94-2.35 4.8-4.58 5.06.36.32.68.94.68 1.9 0 1.37-.01 2.47-.01 2.81 0 .28.18.61.69.5A10.02 10.02 0 0 0 22 12.2C22 6.58 17.52 2 12 2Z"/></svg> GitHub</a>
      <button class="icon-btn menu-btn" id="menuBtn" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="sheet">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      </button>
    </div>
  </div>
</header>

<div class="sheet-bg" id="sheetBg" hidden></div>
<aside class="sheet" id="sheet" aria-label="Menu" aria-hidden="true">
  <button class="icon-btn" id="sheetClose" type="button" aria-label="Close menu">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>
  </button>
  <a href="#product">Product</a>
  <a href="#checkout">Checkout</a>
  <a href="#features">Features</a>
  <a href="#install">Install</a>
  <a class="btn btn-line" href="https://demo.firogate.com" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4.5v15l12-7.5z"/></svg> Try the demo</a>
  <a class="btn btn-main" href="https://github.com/firogate/firogate-ce" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.48 2 2 6.58 2 12.2c0 4.5 2.87 8.32 6.84 9.67.5.1.68-.22.68-.5 0-.24-.01-1.04-.01-1.88-2.78.61-3.37-1.2-3.37-1.2-.46-1.18-1.11-1.5-1.11-1.5-.9-.63.07-.62.07-.62 1 .07 1.53 1.05 1.53 1.05.89 1.55 2.34 1.1 2.91.84.09-.66.35-1.1.63-1.35-2.22-.26-4.56-1.14-4.56-5.07 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.31.1-2.72 0 0 .84-.28 2.75 1.05a9.3 9.3 0 0 1 5 0c1.91-1.33 2.75-1.05 2.75-1.05.55 1.41.2 2.46.1 2.72.64.72 1.03 1.63 1.03 2.75 0 3.94-2.35 4.8-4.58 5.06.36.32.68.94.68 1.9 0 1.37-.01 2.47-.01 2.81 0 .28.18.61.69.5A10.02 10.02 0 0 0 22 12.2C22 6.58 17.52 2 12 2Z"/></svg> GitHub</a>
</aside>

<!-- January 2027 banner (remove after Jan 31, 2027) -->
<div id="jan2027-banner" style="display:none;justify-content:center;padding:0 20px;position:relative;z-index:2;">
  <img src="/assets/2094-2027.webp" alt="2094 - 2027" style="width:100%;max-width:600px;height:auto;display:block;transform:rotate(-1.5deg);filter:drop-shadow(0 4px 12px rgba(0,0,0,.6)) drop-shadow(0 1px 3px rgba(0,0,0,.75));">
</div>
<script>(function(){var d=new Date();if(d.getFullYear()===2027&&d.getMonth()===0){var b=document.getElementById('jan2027-banner');if(b)b.style.display='flex';}})();</script>

<main id="main">
  <section class="hero">
    <div class="wrap hero-in">
      <div class="hero-copy">
      <span class="tag"><i></i>Open source · Self-hosted</span>
      <h1>Accept <em>FIRO</em> on your own server.</h1>
      <p>No custody. No middleman. Every payment goes straight to your wallet.</p>
      <div class="hero-cta">
        <a class="btn btn-main" href="#install">Get started
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
        </a>
        <a class="btn btn-line" href="https://demo.firogate.com" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4.5v15l12-7.5z"/></svg> Try the demo</a>
      </div>
      </div>
      <canvas class="globe" data-globe data-globe-step="2.6" data-globe-hops="4" data-globe-alpha=".6" aria-hidden="true"></canvas>
    </div>
    <div class="wrap">
      <div class="stage">
        <div class="frame">
          <div class="frame-bar"><span></span><span></span><span></span><code>your-server.com/dashboard</code></div>
          <img class="only-dark" src="/dash-dark.webp?v=104accd223" width="1800" height="1125" alt="FiroGate dashboard with sales and recent payments" fetchpriority="high">
          <img class="only-light" src="/dash-light.webp?v=f713f89f0d" width="1800" height="1125" alt="FiroGate dashboard with sales and recent payments" loading="lazy">
        </div>
      </div>
    </div>
    <div class="wrap">
      <div class="facts">
        <div class="fact"><b>0%</b><span>Fees</span></div>
        <div class="fact"><b>100%</b><span>Your keys</span></div>
        <div class="fact"><b>16</b><span>Checkout styles</span></div>
      </div>
    </div>
  </section>

  <section id="product">
    <div class="wrap">
      <div class="head c rv">
        <span class="kicker">Product</span>
        <h2>Everything a store needs.</h2>
      </div>
      <div class="rows">
        <div class="row rv">
          <div class="copy">
            <span class="kicker">Analytics</span>
            <h3>See every sale.</h3>
            <p>Sales, orders and refunds in one place.</p>
          </div>
          <div class="frame">
            <img class="only-dark" src="/analytics-dark.webp?v=9311bc2f60" width="1800" height="1125" alt="Analytics page with sales chart" loading="lazy">
            <img class="only-light" src="/analytics-light.webp?v=005eb1b13c" width="1800" height="1125" alt="Analytics page with sales chart" loading="lazy">
          </div>
        </div>
        <div class="row flip rv">
          <div class="copy">
            <span class="kicker">Payment methods</span>
            <h3>Private or public. You choose.</h3>
            <p>Spark keeps amounts hidden. Transparent works with any wallet.</p>
          </div>
          <div class="frame">
            <img class="only-dark" src="/wallet-dark.webp?v=fcc082f1e1" width="1400" height="504" alt="Spark and transparent payment methods" loading="lazy">
            <img class="only-light" src="/wallet-light.webp?v=5fe82cbfd2" width="1400" height="504" alt="Spark and transparent payment methods" loading="lazy">
          </div>
        </div>
        <div class="row rv">
          <div class="copy">
            <span class="kicker">Recurring</span>
            <h3>Bill every week, month or year.</h3>
            <p>FiroGate sends the pay link for you.</p>
          </div>
          <div class="frame">
            <img class="only-dark" src="/recurring-dark.webp?v=3770397407" width="1400" height="459" alt="Recurring payments list" loading="lazy">
            <img class="only-light" src="/recurring-light.webp?v=86f31610e8" width="1400" height="459" alt="Recurring payments list" loading="lazy">
          </div>
        </div>
        <div class="row flip rv">
          <div class="copy">
            <span class="kicker">Pay links</span>
            <h3>Sell without code.</h3>
            <p>Share a link. Get paid.</p>
          </div>
          <div class="frame">
            <div class="frame-bar"><span></span><span></span><span></span><code>pay.your-server.com</code></div>
            <div style="padding:28px 24px;display:grid;gap:10px">
              <div style="font-size:14px;color:var(--muted)">Pay link</div>
              <div style="font-size:20px;font-weight:600;color:var(--ink)">Share a link. Get paid.</div>
              <div style="font-size:14px;color:var(--muted)">No code, no storefront — just a hosted payment page.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <section id="checkout">
    <div class="wrap">
      <div class="head c rv">
        <span class="kicker">Checkout</span>
        <h2>16 checkout styles. Pick yours.</h2>
        <p>Your colours, your logo, your store name.</p>
      </div>
      <div class="styles rv">
        <figure><div class="frame" style="padding:28px 20px;text-align:center;min-height:120px;display:flex;align-items:center;justify-content:center"><figcaption style="font-size:16px;font-weight:600;color:var(--ink)">Fintech</figcaption></div></figure>
        <figure><div class="frame" style="padding:28px 20px;text-align:center;min-height:120px;display:flex;align-items:center;justify-content:center"><figcaption style="font-size:16px;font-weight:600;color:var(--ink)">Receipt</figcaption></div></figure>
        <figure><div class="frame" style="padding:28px 20px;text-align:center;min-height:120px;display:flex;align-items:center;justify-content:center"><figcaption style="font-size:16px;font-weight:600;color:var(--ink)">Brutalist</figcaption></div></figure>
      </div>
      <div class="more rv"><a class="btn btn-line" href="https://demo.firogate.com" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4.5v15l12-7.5z"/></svg> Try them live</a></div>
    </div>
  </section>

  <section id="features">
    <div class="wrap">
      <div class="head rv">
        <span class="kicker">Features</span>
        <h2>Built in. Ready to run.</h2>
      </div>
      <ul class="list rv">
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Spark private payments</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Transparent payments</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Hosted checkout</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Pay links</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Recurring billing</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Refunds</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Signed webhooks</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>REST API</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Scoped API keys</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Two-factor sign-in</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Telegram alerts</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>Docker deploy</li>
      </ul>
    </div>
  </section>

  <section id="install">
    <div class="wrap dev">
      <div class="head rv">
        <span class="kicker">Install</span>
        <h2>Running in three commands.</h2>
        <p>Docker on your server, VPS or Tor.</p>
        <div class="dev-links">
          <a class="btn btn-line btn-sm" href="https://github.com/firogate/firogate-ce/blob/main/BUILD.md" target="_blank" rel="noopener">Setup guide</a>
          <a class="btn btn-line btn-sm" href="https://github.com/firogate/firogate-ce/blob/main/AUDIT.md" target="_blank" rel="noopener">Trust model</a>
        </div>
      </div>
      <div class="term rv">
        <div class="term-bar">
          <span>terminal</span>
          <button class="copy-btn" id="copyBtn" type="button">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M6 15.5H5A1.5 1.5 0 0 1 3.5 14V5A1.5 1.5 0 0 1 5 3.5h9A1.5 1.5 0 0 1 15.5 5v1"/></svg>
            <span id="copyLabel">Copy</span>
          </button>
        </div>
<pre id="codeBody"><span class="k">git</span> clone https://github.com/firogate/firogate-ce.git
<span class="k">cd</span> firogate-ce
<span class="k">cp</span> .env.example .env   <span class="c"># add your Firo node details</span>
<span class="k">docker</span> compose up -d</pre>
      </div>
    </div>
  </section>

  <div class="cta">
    <div class="wrap rv">
      <div class="cta-tile">
      <canvas class="globe" data-globe data-globe-start="160" aria-hidden="true"></canvas>
      <h2>Start taking FIRO today.</h2>
      <div class="hero-cta">
        <a class="btn btn-main" href="#install">Get started</a>
        <a class="btn btn-line" href="https://demo.firogate.com" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4.5v15l12-7.5z"/></svg> Try the demo</a>
      </div>
      </div>
    </div>
  </div>
</main>

<footer>
  <div class="wrap foot">
    <nav aria-label="Footer">
      <a href="https://github.com/firogate/firogate-ce" target="_blank" rel="noopener">GitHub</a>
      <a href="https://github.com/firogate/firogate-ce/blob/main/BUILD.md" target="_blank" rel="noopener">Build &amp; Run</a>
      <a href="https://github.com/firogate/firogate-ce/blob/main/SECURITY.md" target="_blank" rel="noopener">Security</a>
      <a href="https://github.com/firogate/firogate-ce/blob/main/LEGAL.md" target="_blank" rel="noopener">Legal</a>
    </nav>
    <div class="tip">
      <span>Tips</span>
      <code id="tipAddress">@firogate</code>
      <button class="icon-btn" id="tipCopyBtn" type="button" aria-label="Copy Spark address">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M6 15.5H5A1.5 1.5 0 0 1 3.5 14V5A1.5 1.5 0 0 1 5 3.5h9A1.5 1.5 0 0 1 15.5 5v1"/></svg>
      </button>
    </div>
  </div>
</footer>

<script src="/js/globe.js?v=9021862d98" defer></script>
<script>
(function () {
  var btn = document.getElementById('menuBtn'), sheet = document.getElementById('sheet'), bg = document.getElementById('sheetBg'), close = document.getElementById('sheetClose');
  if (!btn || !sheet || !bg) return;
  function open() {
    bg.hidden = false;
    requestAnimationFrame(function () { sheet.classList.add('on'); bg.classList.add('on'); });
    sheet.setAttribute('aria-hidden', 'false'); btn.setAttribute('aria-expanded', 'true');
    document.body.style.overflow = 'hidden'; close.focus();
  }
  function shut() {
    sheet.classList.remove('on'); bg.classList.remove('on');
    sheet.setAttribute('aria-hidden', 'true'); btn.setAttribute('aria-expanded', 'false');
    document.body.style.overflow = '';
    setTimeout(function () { bg.hidden = true; }, 250);
  }
  btn.addEventListener('click', open);
  close.addEventListener('click', function () { shut(); btn.focus(); });
  bg.addEventListener('click', shut);
  sheet.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', shut); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && sheet.classList.contains('on')) { shut(); btn.focus(); } });
})();

(function () {
  var body = document.body, t = document.getElementById('themeToggle'), s = null;
  try { s = sessionStorage.getItem('firogate-theme'); } catch (e) {}
  if (!s && window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches) s = 'light';
  if (s === 'light') body.setAttribute('data-theme', 'light');
  t.addEventListener('click', function () {
    var light = body.getAttribute('data-theme') === 'light';
    body.setAttribute('data-theme', light ? 'dark' : 'light');
    try { sessionStorage.setItem('firogate-theme', light ? 'dark' : 'light'); } catch (e) {}
  });
})();

function fgCopy(text, done) {
  if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(text).then(done).catch(done); return; }
  var ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); } catch (e) {}
  document.body.removeChild(ta); done();
}

(function () {
  var b = document.getElementById('copyBtn'), l = document.getElementById('copyLabel'), c = document.getElementById('codeBody');
  if (!b || !c) return;
  b.addEventListener('click', function () {
    var text = c.innerText.split('\\n').map(function (x) { return x.replace(/\\s+#.*$/, ''); }).join('\\n');
    fgCopy(text, function () { l.textContent = 'Copied'; setTimeout(function () { l.textContent = 'Copy'; }, 1600); });
  });
})();

(function () {
  var b = document.getElementById('tipCopyBtn'), a = document.getElementById('tipAddress');
  if (!b || !a) return;
  b.addEventListener('click', function () {
    fgCopy(a.textContent.trim(), function () { b.setAttribute('aria-label', 'Copied'); b.style.color = 'var(--accent)'; setTimeout(function () { b.setAttribute('aria-label', 'Copy Spark address'); b.style.color = ''; }, 1600); });
  });
})();

(function () {
  var els = document.querySelectorAll('.rv');
  if (!('IntersectionObserver' in window)) { els.forEach(function (e) { e.classList.add('in'); }); return; }
  var io = new IntersectionObserver(function (en) {
    en.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add('in'); io.unobserve(x.target); } });
  }, { threshold: .12, rootMargin: '0px 0px -40px 0px' });
  els.forEach(function (e) { io.observe(e); });
})();
</script>
</body>
</html>
`;

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (path !== "/" && env.ASSETS) {
      const asset = await env.ASSETS.fetch(request);
      if (asset.status !== 404) return asset;
    }
    return new Response(HTML, {
      headers: {
        "content-type": "text/html; charset=UTF-8",
        "cache-control": "public, max-age=300",
        "x-content-type-options": "nosniff",
        "referrer-policy": "strict-origin-when-cross-origin",
      },
    });
  },
};
