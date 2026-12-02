// 项目书 Markdown → 分页 HTML（Paged.js），再由 print_pdf.js 打印为 PDF。
// 用法：node build_html.js <项目书.md> <diagram-svg 目录> <输出 html>
const fs = require('fs');
const path = require('path');
const { marked } = require("marked");

const [, , mdPath, svgDir, outPath] = process.argv;
let md = fs.readFileSync(mdPath, 'utf8');

// 封面与目录由本脚本生成：去掉书名行到“# 板块一”之间的内容
const firstPart = md.search(/^# 板块一/m);
const titleLine = md.match(/^# (.+)$/m)[1];
md = md.slice(firstPart);

// 照片：按所在节的标题关键词插入（节首段之后）
const PHOTOS = [
  { key: /^## .*AFE4490/, file: 'img/spo2.jpg', cap: '血氧节点本地屏实拍（SpO₂ 95%，PR 88 bpm）' },
  { key: /^## .*ADS1292R/, file: 'img/ecg.jpg', cap: '心电呼吸节点本地屏实拍（心电模拟器 70 bpm，RR 15 次/分）' },
  { key: /^## .*HKB-08B\+/, file: 'img/nibp.jpg', cap: '血压节点本地屏实拍（一次测量 120/70 mmHg）' },
  { key: /^## .*GY-?6[14]4/, file: 'img/temp.jpg', cap: '体温节点本地屏实拍（室温下物体温度 24.5 °C，北京时间显示）' },
  { key: /^## .*网页/, file: 'img/cloud.png', cap: '云端监护页面实拍（心电、脉搏波、呼吸波形与数值，AI 播报条）' },
];

const tokens = marked.lexer(md);
let chapter = 0, fig = 0, diagram = 0;
const out = [];
const toc = [];
let pendingPhoto = null;
let slug = 0;

const renderer = new marked.Renderer();

function figure(inner, caption, cls = '') {
  fig += 1;
  return `<figure class="${cls}">${inner}<figcaption>图 ${fig}：${caption}</figcaption></figure>`;
}

let lastHeading = '';
let pendingCaption = null;   // 正文里手写的“**图 x：标题**”改作下一张图的图题
for (const t of tokens) {
  if (t.type === 'heading') {
    const text = t.text.replace(/\*\*/g, '');
    if (t.depth === 1) chapter += 1;
    const id = `h${++slug}`;
    if (t.depth <= 2) toc.push({ depth: t.depth, id, text });
    lastHeading = text.replace(/^[\d.]+\s*/, '').replace(/^附录\s*[A-D]\s*/, '');
    out.push(`<h${t.depth} id="${id}">${marked.parseInline(t.text, { renderer })}</h${t.depth}>`);
    if (t.depth <= 2) {   // 三级标题不打断待插入的照片
      pendingPhoto = t.depth === 2 ? PHOTOS.find((p) => !p.used && p.key.test(t.raw.trim())) : null;
      if (pendingPhoto) pendingPhoto.used = true;
    }
    continue;
  }
  if (t.type === 'paragraph' && /^\*\*图\s*[^：:*]+[：:]/.test(t.raw.trim())) {
    pendingCaption = t.raw.trim().replace(/^\*\*图\s*[^：:*]+[：:]\s*/, '').replace(/\*\*$/, '');
    continue;
  }
  const img = t.type === 'paragraph' && t.tokens?.length === 1 && t.tokens[0];
  if (img?.type === 'image' && img.href.startsWith('build/pdf/img/datasheet/')) {
    out.push(figure(`<img src="${img.href.slice('build/pdf/'.length)}" alt="${img.text}">`, pendingCaption, 'datasheet'));
    pendingCaption = null;
    continue;
  }
  if (t.type === 'code' && t.lang === 'mermaid') {
    diagram += 1;
    const svg = fs.readFileSync(path.join(svgDir, `d${String(diagram).padStart(2, '0')}.svg`), 'utf8');
    const vb = svg.match(/viewBox="([\d.\s-]+)"/);
    const [, , w, h] = vb ? vb[1].trim().split(/\s+/).map(Number) : [0, 0, 1, 1];
    const wide = w / h > 2.6;
    out.push(figure(`<div class="svg">${svg}</div>`, pendingCaption || lastHeading, wide ? 'diagram wide' : (h / w > 1.6 ? 'diagram tall' : 'diagram')));
    pendingCaption = null;
    continue;
  }
  if (t.type === 'hr') continue;
  out.push(marked.parser([t], { renderer }));
  if (pendingPhoto && t.type !== 'space' && t.type !== 'heading') {
    out.push(figure(`<img src="${pendingPhoto.file}" alt="">`, pendingPhoto.cap, 'photo'));
    pendingPhoto = null;
  }
}

const tocHtml = toc.map((e) => `<li class="toc-${e.depth}"><a href="#${e.id}">${e.text}</a></li>`).join('\n');
const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>${titleLine}</title>
<link rel="stylesheet" href="book.css">
<script>window.PagedConfig = { auto: true, after: () => { window.__pagedDone = true; } };</script>
<script src="paged.polyfill.js"></script></head><body>
<section class="cover">
  <div class="cover-title">${titleLine}</div>
  <div class="cover-sub">基于 STM32F407 与 CANopen 的五节点多参数生理监护系统</div>
  <div class="cover-meta">工程样机 · 非临床用途<br>源码与镜像冻结日期：2026 年 11 月 30 日</div>
</section>
<nav class="toc"><h1 class="toc-title">目　录</h1><ul>${tocHtml}</ul></nav>
<main>${out.join('\n')}</main></body></html>`;
// 短单元格（≤8 个字且无标签）不折行，避免窄列把“实时性”拆成三行
const finalHtml = html.replace(/<(td|th)( align="[a-z]+")?>([^<]{1,8})<\/(td|th)>/g, (m, tag, al, txt) => `<${tag}${al || ''} class="nw">${txt}</${tag}>`);
fs.writeFileSync(outPath, finalHtml);
console.log('chapters', chapter, 'diagrams', diagram, 'toc', toc.length);
