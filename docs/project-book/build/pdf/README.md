# PDF 构建

源文件 `../../五板多参数监护仪项目书.md`；照片已转正并压缩，放在 `img/`。在临时目录执行，不在仓库里安装依赖：

```bash
B=<仓库>/docs/project-book
npm i @mermaid-js/mermaid-cli@11.4.2 marked@12.0.2 pagedjs@0.4.3
mkdir -p pdf && cp $B/build/pdf/*.js $B/build/pdf/book.css $B/build/pdf/svg-config.json pdf/ && cp -r $B/build/pdf/img pdf/
cp node_modules/pagedjs/dist/paged.polyfill.js pdf/
python3 $B/build/extract.py $B/五板多参数监护仪项目书.md && mv mmd pdf/svg   # 按正文顺序抽取 Mermaid
cd pdf
for f in svg/*.mmd; do b=$(basename $f .mmd); npx mmdc -p ../puppeteer.json -c svg-config.json -i $f -o svg/$b.svg -I svg-$b; done
node build_html.js $B/五板多参数监护仪项目书.md svg book.html
node print_pdf.js book.html book.pdf        # 需本机 Chrome（/usr/bin/google-chrome）与思源字体
```

- `puppeteer.json` 只写 `{"args":["--no-sandbox"]}` 即可。
- 正文里写成“**图 x：标题**”的一段，会作为紧跟其后那张图的图题。
- 照片按所在二级标题的关键词插入（AFE4490、ADS1292R、HKB-08B+、GY-614、网页）。

ADS1292R 手册截图在 `img/datasheet/`。正文相对路径以 Markdown 所在目录为基准，构建时与 Mermaid 和实拍共用连续图号。
