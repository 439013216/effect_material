# 免费商用字体库

这个目录用于保存可商用字体资产及其授权文件。新增字体时，把字体文件放到本目录或子目录，把 license 放到 `licenses/`，再在 `font_sources.json` 中登记 `file`、`license_file` 和来源链接。

## 查看字体效果

```powershell
cd C:\Users\ls\workspace\素材库\字体库
python .\font_gallery.py
```

打开脚本输出的本地地址，默认是：

```text
http://127.0.0.1:8765/index.html
```

页面每 10 秒会自动重新扫描字体库。新增、删除、替换字体后，等待自动扫描或点击“刷新扫描”即可更新。

## 授权判断

`font_sources.json` 中登记且对应 `license_file` 存在的字体，会在展示页标记为“已登记 license”。没有登记来源或没有本地 license 文件的字体仍会展示，但会标记为“缺授权记录”，不要直接用于商用成片。可以把字体放到子目录中，展示页会递归扫描。

本次新增/确认的 100 个字体登记项使用 `SIL Open Font License 1.1`。这表示可以商用、嵌入、部署和再分发字体文件，但字体版权仍属于原作者/项目；保留 license 文件是合规使用证据，不代表取得字体版权所有权。
