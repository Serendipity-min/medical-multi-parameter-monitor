# 项目书构建

修改 `01`–`05` 任一分篇后，按以下步骤重新生成合并版和 Word 版（在任意临时目录执行，不在仓库内装依赖）：

```bash
B=<仓库>/docs/project-book
python3 $B/build/combine.py $B                  # 生成 项目书.md
npm i @mermaid-js/mermaid-cli@11.4.2 marked@12.0.2 docx@9.0.2
python3 $B/build/extract.py $B/项目书.md          # 抽出 18 张 Mermaid 到 mmd/
for f in mmd/*.mmd; do npx mmdc -p $B/build/puppeteer.json -c $B/build/mmd-config.json -i $f -o ${f%.mmd}.png -s 2 -b white; done
node $B/build/build_docx.js $B/项目书.md mmd $B/项目书.docx
```

- `puppeteer.json` 可加 `"executablePath"` 指向本机 Chrome；中文字体用 Noto CJK。
- 宽高比大于 3 的图会单独放在横向页面。
- 生成后需删除 zip 里的目录条目，`[Content_Types].xml` 放第一个（2026-11-30 版本已处理）。
