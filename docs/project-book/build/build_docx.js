// 把合成后的项目书 Markdown 转成 Word：标题 / 段落 / 列表 / 表格 / 代码 / Mermaid 图片（预先渲染的 PNG）。
const fs = require('fs');
const path = require('path');
const { marked } = require('marked');
const d = require('docx');
const {
  Document, Packer, Paragraph, TextRun, ExternalHyperlink, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, ImageRun, AlignmentType, LevelFormat, PageOrientation,
  TableOfContents, Footer, Header, PageNumber, TableLayoutType,
} = d;

const [, , mdPath, imgDir, outPath] = process.argv;
const md = fs.readFileSync(mdPath, 'utf8');
const tokens = marked.lexer(md);

const BODY = { ascii: 'Calibri', hAnsi: 'Calibri', eastAsia: '宋体', cs: 'Calibri' };
const HEAD = { ascii: 'Calibri', hAnsi: 'Calibri', eastAsia: '黑体', cs: 'Calibri' };
const MONO = { ascii: 'Consolas', hAnsi: 'Consolas', eastAsia: '宋体', cs: 'Consolas' };
const A4 = { width: 11906, height: 16838 };
const MARGIN = 1134; // 2 cm
const PORTRAIT_W = A4.width - 2 * MARGIN;   // 9638 twips
const LANDSCAPE_W = A4.height - 2 * MARGIN; // 14570 twips
const twipsToPx = (t) => Math.floor(t / 1440 * 96);

let diagram = 0;
let listInstance = 0;
const sections = [];
let current = [];
let first = true;

function decode(s) {
  return s.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
}

// 行内：粗体、斜体、行内代码、链接、换行
function inline(toks, style = {}, size) {
  const runs = [];
  for (const t of toks || []) {
    const base = { font: BODY, size, ...style };
    switch (t.type) {
      case 'strong': runs.push(...inline(t.tokens, { ...style, bold: true }, size)); break;
      case 'em': runs.push(...inline(t.tokens, { ...style, italics: true }, size)); break;
      case 'del': runs.push(...inline(t.tokens, { ...style, strike: true }, size)); break;
      case 'codespan': runs.push(new TextRun({ ...base, text: decode(t.text), font: MONO, shading: { type: ShadingType.CLEAR, fill: 'F2F2F2', color: 'auto' } })); break;
      case 'link':
        runs.push(new ExternalHyperlink({ link: t.href, children: inline(t.tokens, { ...style, style: 'Hyperlink' }, size) }));
        break;
      case 'br': runs.push(new TextRun({ ...base, break: 1 })); break;
      case 'text':
        if (t.tokens) runs.push(...inline(t.tokens, style, size));
        else runs.push(new TextRun({ ...base, text: decode(t.text) }));
        break;
      case 'escape': runs.push(new TextRun({ ...base, text: decode(t.text) })); break;
      case 'html': runs.push(new TextRun({ ...base, text: decode(t.text.replace(/<br\s*\/?>/g, ' ')) })); break;
      default: runs.push(new TextRun({ ...base, text: decode(t.raw || '') }));
    }
  }
  return runs;
}

function flushSection(orientation) {
  if (current.length) sections.push({ orientation, children: current });
  current = [];
}

function imageParagraphs(file) {
  const buf = fs.readFileSync(file);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const wide = w / h > 3;
  const maxW = twipsToPx(wide ? LANDSCAPE_W : PORTRAIT_W);
  const maxH = wide ? 560 : 860;
  let scale = Math.min(maxW / (w / 2), maxH / (h / 2), 1.0); // PNG 按 2 倍渲染
  const width = Math.round(w / 2 * scale), height = Math.round(h / 2 * scale);
  const p = new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 },
    children: [new ImageRun({ type: 'png', data: buf, transformation: { width, height } })] });
  return { p, wide };
}

function list(token, level, out) {
  const ordered = token.ordered;
  const instance = ++listInstance;
  for (const item of token.items) {
    let firstPara = true;
    for (const sub of item.tokens) {
      if (sub.type === 'list') { list(sub, level + 1, out); continue; }
      const toks = sub.type === 'text' ? (sub.tokens || [{ type: 'text', text: sub.text }]) : (sub.tokens || [{ type: 'text', text: sub.raw }]);
      out.push(new Paragraph({
        children: inline(toks),
        numbering: firstPara ? { reference: ordered ? 'num' : 'bullet', level: Math.min(level, 2), instance } : undefined,
        indent: firstPara ? undefined : { left: 720 * (level + 1) },
        spacing: { after: 40 },
      }));
      firstPara = false;
    }
  }
}

function table(token) {
  const ncol = token.header.length;
  // 列宽按各列文字长度估计，最小 8%
  const lens = token.header.map((h, i) => Math.max(h.text.length, ...token.rows.map((r) => (r[i] ? r[i].text.length : 0))));
  const capped = lens.map((l) => Math.min(Math.max(l, 4), 60));
  const sum = capped.reduce((a, b) => a + b, 0);
  let widths = capped.map((l) => Math.max(Math.round(PORTRAIT_W * l / sum), Math.round(PORTRAIT_W * 0.08)));
  const scale = PORTRAIT_W / widths.reduce((a, b) => a + b, 0);
  widths = widths.map((w) => Math.floor(w * scale));
  widths[ncol - 1] += PORTRAIT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: 'A6A6A6' };
  const borders = { top: border, bottom: border, left: border, right: border };
  const cell = (c, i, header) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    borders,
    shading: header ? { type: ShadingType.CLEAR, fill: 'DCE6F1', color: 'auto' } : undefined,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({ children: inline(c.tokens, header ? { bold: true } : {}, 18) })],
  });
  return new Table({
    width: { size: PORTRAIT_W, type: WidthType.DXA },
    columnWidths: widths,
    layout: TableLayoutType.FIXED,
    rows: [
      new TableRow({ tableHeader: true, children: token.header.map((c, i) => cell(c, i, true)) }),
      ...token.rows.map((r) => new TableRow({ children: r.map((c, i) => cell(c, i, false)) })),
    ],
  });
}

function code(token) {
  return token.text.split('\n').map((line, i, all) => new Paragraph({
    shading: { type: ShadingType.CLEAR, fill: 'F2F2F2', color: 'auto' },
    spacing: { before: i === 0 ? 80 : 0, after: i === all.length - 1 ? 80 : 0, line: 260 },
    children: [new TextRun({ text: line || ' ', font: MONO, size: 16 })],
  }));
}

for (const t of tokens) {
  switch (t.type) {
    case 'heading': {
      const text = decode(t.text.replace(/\*\*/g, ''));
      if (t.depth === 1 && first) {
        current.push(new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, spacing: { before: 2400, after: 600 }, children: [new TextRun({ text, font: HEAD, size: 44, bold: true })] }));
        current.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 2400 }, children: [new TextRun({ text: '冻结日期：2026-11-30', font: BODY, size: 24 })] }));
        current.push(new Paragraph({ pageBreakBefore: true, children: [new TextRun({ text: '目录', font: HEAD, size: 32, bold: true })] }));
        current.push(new TableOfContents('目录', { hyperlink: true, headingStyleRange: '1-3' }));
        first = false;
        break;
      }
      const level = [null, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3, HeadingLevel.HEADING_4][Math.min(t.depth, 4)];
      current.push(new Paragraph({ heading: level, pageBreakBefore: t.depth === 1, children: inline(t.tokens, { font: HEAD, bold: true }, undefined) }));
      break;
    }
    case 'paragraph': {
      // 书名下的目录列表由 Word 目录代替，跳过“**目录**”段与其列表
      if (t.text === '**目录**') { t._skipNextList = true; current._skipList = true; break; }
      current.push(new Paragraph({ children: inline(t.tokens), spacing: { after: 100 } }));
      break;
    }
    case 'list':
      if (current._skipList) { current._skipList = false; break; }
      list(t, 0, current);
      break;
    case 'table': current.push(table(t)); current.push(new Paragraph({ spacing: { after: 60 }, children: [] })); break;
    case 'code':
      if (t.lang === 'mermaid') {
        diagram += 1;
        const { p, wide } = imageParagraphs(path.join(imgDir, `d${String(diagram).padStart(2, '0')}.png`));
        if (wide) {
          flushSection(PageOrientation.PORTRAIT);
          current.push(p);
          flushSection(PageOrientation.LANDSCAPE);
        } else current.push(p);
      } else current.push(...code(t));
      break;
    case 'blockquote':
      for (const sub of t.tokens) {
        if (sub.type === 'paragraph') current.push(new Paragraph({
          indent: { left: 360 }, border: { left: { style: BorderStyle.SINGLE, size: 12, color: 'A6A6A6', space: 8 } },
          spacing: { after: 100 }, children: inline(sub.tokens, { color: '555555' }),
        }));
        else if (sub.type === 'list') list(sub, 0, current);
      }
      break;
    case 'hr': case 'space': break;
    default:
      if (t.raw && t.raw.trim()) current.push(new Paragraph({ children: [new TextRun({ text: decode(t.raw.trim()), font: BODY })] }));
  }
}
flushSection(PageOrientation.PORTRAIT);

const footer = new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: BODY, size: 18 })] })] });
const header = new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: '五板多参数监护仪 · 项目书（工程样机，非临床用途）', font: BODY, size: 16, color: '808080' })] })] });

const heading = (size) => ({ run: { font: HEAD, size, bold: true, color: '1F3864' }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true } });
const doc = new Document({
  creator: 'MMPM', title: '五板多参数监护仪 · 项目书',
  features: { updateFields: true },
  styles: {
    default: {
      document: { run: { font: BODY, size: 21 }, paragraph: { spacing: { line: 300 } } },
      title: { run: { font: HEAD, size: 44, bold: true }, paragraph: { spacing: { before: 0, after: 0 }, keepNext: true } },
      heading1: heading(32), heading2: heading(28), heading3: heading(24), heading4: heading(22),
    },
  },
  numbering: {
    config: [
      { reference: 'bullet', levels: [0, 1, 2].map((l) => ({ level: l, format: LevelFormat.BULLET, text: ['●', '○', '■'][l], alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 420 * (l + 1), hanging: 260 } } } })) },
      { reference: 'num', levels: [0, 1, 2].map((l) => ({ level: l, format: [LevelFormat.DECIMAL, LevelFormat.LOWER_LETTER, LevelFormat.LOWER_ROMAN][l], text: `%${l + 1}.`, alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 420 * (l + 1), hanging: 300 } } } })) },
    ],
  },
  sections: sections.map((s) => ({
    properties: { page: { size: { width: A4.width, height: A4.height, orientation: s.orientation }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
    headers: { default: header }, footers: { default: footer },
    children: s.children,
  })),
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(outPath, b); console.log('written', outPath, b.length, 'sections', sections.length, 'diagrams', diagram); });
