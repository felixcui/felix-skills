---
name: news-collect
description: "一站式资讯收集工具 V2：抓取文章 → 生成摘要 → 推送飞书 → 入库 IMA。支持微信公众号、普通网页、Twitter/X，完全自动化处理。NotebookLM 已停用。"
metadata: { "openclaw": { "emoji": "📰", "requires": { "bins": ["python3"] } } }
---

# News Collect V2 - 增强版资讯收集工具

一个脚本完成所有操作：抓取文章 → 生成摘要 → 推送飞书 → 入库 IMA

> **NotebookLM 已停用（2026-11-18）**：`--notebook` / `--no-notebook` 参数已从脚本移除，结果 JSON 里不再有 `notebooklm` 字段。下方仍保留的 NotebookLM 章节仅为历史资料，**不要再按它们操作，也不要重新加回参数**。

## 🆕 V2 新增功能

- ✅ **多格式生成**：支持报告、思维导图、PPT、播客、Quiz（历史能力，当前流程不再涉及）
- ✅ **批量处理**：支持从文件批量处理多个URL
- ✅ **改进的微信抓取**：使用requests+BeautifulSoup，更稳定
- ✅ **默认投递**：默认推送到飞书和 IMA（NotebookLM 已停用）

## 功能特点

- ✅ **一站式处理**：一个命令完成抓取、摘要、推送全流程
- ✅ **多引擎摘要**：默认使用 GLM API 生成摘要，支持纯规则引擎兜底
- ✅ **支持多源**：微信公众号、普通网页、Twitter/X 自动识别
- ✅ **自动降级**：LLM 不可用时自动使用规则生成摘要
- ✅ **自动推送**：支持飞书 webhook 推送
- ❌ **NotebookLM 集成已移除**（2026-11-18）

## 前置要求

- Python 3.6+
- Hermes 配置文件中有 GLM API key（`~/.hermes/config.yaml`，默认摘要引擎自动读取）
- ~~NotebookLM CLI~~（已停用，无需安装）
- requests、beautifulsoup4、pyyaml 库

安装依赖：
```bash
pip3 install requests beautifulsoup4 pyyaml
```

## 使用方法

### 基础用法（抓取 + 摘要 + 飞书/IMA 分发）

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <文章URL>
```

> ⚠️ **别用裸 `python3`**：本机 `python3` 解析到 `/usr/bin/python3`（3.9），而 `PYTHONPATH` 指向 Hermes 安装的 3.14 venv site-packages——3.9 去 import 3.14 的 `urllib3` 会在 `import requests` 处直接炸：`TypeError: unsupported operand type(s) for |: 'type' and 'type'`（报在 `urllib3/_base_connection.py`，看着像依赖坏了，其实是解释器版本错配）。固定写 `/opt/homebrew/bin/python3`（3.14）即可，不需要装包、也不需要改 `PYTHONPATH`。
>
> **cron 里同样要写绝对路径**：cron 由网关进程拉起，PATH 里 `/usr/bin` 排在 `/opt/homebrew/bin` 前面，且 `PYTHONPATH` 依旧指向 3.14 venv——裸 `python3` 在交互式会话里可能碰巧能跑，到了 06:30 的定时任务里就炸。写 cron prompt 时把解释器写成 `/opt/homebrew/bin/python3 <绝对脚本路径>`，并在 prompt 里加一句“必须用绝对路径，不要用裸 python3”。
>
> **改本文件里的命令时不要全局替换 `python3`**：文件里既有裸 `python3` 也有 `/opt/homebrew/bin/python3`，直接 replace_all 会把后者变成 `/opt/homebrew/bin//opt/homebrew/bin/python3`（`ok: true`，不报错）。按 `^python3 `、`` `python3 ``、`> python3 ` 这几种前缀分别替换，改完 `grep -c '/opt/homebrew/bin//'` 应为 0。

> 默认情况下，脚本会将结果推送到飞书和 IMA。NotebookLM 已停用，没有对应开关。

示例：
```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py "https://mp.weixin.qq.com/s/nhzMNSc_-TQefSLz9Gb08A"
```

### ~~生成 NotebookLM 格式~~（已停用）

`--notebook` / `--format` 已从脚本移除，这些命令现在会直接报 `unrecognized arguments`，**不要照抄**。

### 批量处理

```bash
# 创建URL文件
echo "https://mp.weixin.qq.com/s/url1" > urls.txt
echo "https://example.com/article2" >> urls.txt

# 批量处理
/opt/homebrew/bin/python3 scripts/collect_v2.py --batch urls.txt
```

### 仅抓取不推送（改脚本后的冒烟测试也走这条）

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --no-push
```

> ⚠️ **冒烟测试会留下副本 md**：同名文章已存在时 `save_raw_markdown()` 会自动加 `_2` 后缀，跑完 `raw/` 里就多一份没有入库记录的孤儿文件。验证完立刻删掉它（按刚输出的 `raw_markdown_path` 精确删除），否则下次按标题找文件会挑错版本。
>
> 想验证改动流程，用**已经入过库的 URL** 跑 `--no-push`：不写表、不导 IMA，只走抓取→摘要→本地 md，足够暴露参数/步骤改动的问题。

### 自定义 webhook

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --webhook "https://your-webhook-url"
```

### 选择摘要引擎

```bash
# GLM API（默认，速度快）
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --summary-engine glm

# 纯规则提取（无 API 调用）
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --summary-engine rule
```

> GLM API 配置自动从 `~/.hermes/config.yaml` 读取。如果 GLM 不可用（余额不足、网络等），自动降级为规则提取。

### 调整摘要长度

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --summary-length 150
```

> **摘要必须是纯文本（2026-11-16 起）**：提示词明确禁止 Markdown，且 `_strip_markdown_markup()` 会在返回前再剥一遍 `**加粗**`、`#`、`- / 1.` 列表、`` `代码` `` 和表格符号。原因：飞书多维表格的 `description` 字段和飞书消息都不渲染 Markdown，带星号会原样显示。改写摘要或手工回填 `description` 时同样不要用 Markdown。

### 自定义文章保存路径

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --output-dir ~/Desktop/my_news
```
> 默认会将抓取的文章 Markdown 存储到 `~/work/github/media-conent/raw` 目录中。支持 `~/` 写法。

## 单篇链接的固定批处理（已验证省往返的组合）

用户只发一个 URL 时按这个顺序走，每篇固定 4 次调用：

1. **一个 `terminal` 同时 curl + 拉快照**（互不依赖，别拆两轮）：`curl -sS -m 30 -A '<桌面 Chrome UA>' "<URL>" -o artNN.html`，并 `+record-list --base-token … --table-id … --as user --limit 80 --sort-json '[{"field":"updatetime","desc":true}]' --format ndjson --output ./r80aNN.ndjson --overwrite`。再一个 `execute_code` 从 `artNN.html` 取 `og:title` / `name="author"` / `var nickname = htmlDecode("…")`，对 80 条做归一化比对（`re.sub(r'[\s\W]','',t)`），打印「完全匹配条数」与「前 10 字命中的近似标题」（近似命中不是重复，读它 `description` 再判）。
   - 顺手量 `len(og:title)`：>40 或含换行 → 脏标题页，先看下一节「og:title 被塞进整篇正文」，别直接跑脚本。
2. **跑脚本**：`/opt/homebrew/bin/python3 scripts/collect_v2.py "<URL>"`，从末尾 JSON 取 `raw_markdown_path` 与 `title`。
3. **一个 `execute_code` 完成改摘要 + 造 payload**：读 md → 写好摘要字符串先 `print(len(s))` 调到 470~560 → `re.sub(r'## 摘要\n\n.*?\n\n---', '## 摘要\n\n'+s+'\n\n---', md, count=1, flags=re.S)` 写回 md → `json.dump({'update_records':{rid:{'description':s}}}, open('./updNNN.json','w'))`。`rid` 用第 1 步快照里标题匹配的那条，别取「最新一条」。
4. **一个 `terminal` 收尾**：`check_summary_facts.py "<raw.md>"`（看 N 与退出码，N 明显偏少要人工 grep）→ `+record-batch-update … --json @./updNNN.json` → `sleep 5` → `+record-list --limit 1 … --format ndjson --output ./rNNN.ndjson --overwrite` 回读，**先核对首条 title 与本文一致**再断言 `record_id / category / len(description)`（对不上就回 80 条快照按标题找）。回读那次若 `--output` 文件根本没落盘（解析时 FileNotFoundError），单独重跑一遍 `record-list` 再判——前面 `+record-batch-update` 可能已经成功，不要当成回填失败再写一遍。

回执照 [templates/single-article-receipt.md](templates/single-article-receipt.md)：标题 + 3~6 行摘要 + 一行落盘（📄 本地 md ｜ ✅ 飞书表 ｜ ✅ devmaster ｜ ✅ IMA）+ 至多两句相关。

## 脚本跑到一半挂掉（第 4 步飞书推送超时）怎么补

症状：输出停在 `[4/6] 推送到飞书多维表格...` → `❌ 推送失败: Command '[... +record-batch-create ...]' timed out after 30 seconds`，然后脚本退出。此时 **md 已写好、表里没有记录、devmaster 与 IMA 两步没跑**。

- **别重跑 `collect_v2.py`**：会再生成一份 `_2.md` 副本并重算摘要，而你已经拿到 md 了。
- **先确认没落库**：`+record-list --limit 3 --sort-json '[{"field":"updatetime","desc":true}]'`，标题不在里面才走手工补建（有时命令超时但记录其实写进去了，重建成同标题两条）。
- **补建记录时用扩写后的摘要**，不要用脚本初稿：读 md → 改 `## 摘要` 到 470~560 字写回 → 用同一段字符串造 `{"fields":["title","link","description","source","category","updatetime"],"rows":[[...]]}` 走 `+record-batch-create --json @./add_x.json` → `sleep 3` 后回读取 `record_id`、核对 len(description)。
- **第 5/6 步单独补跑**（import 模块直接调函数，别手写 HTTP）：

```bash
cd ~/.hermes/skills/felix-skills/skills/news-collect/scripts && /opt/homebrew/bin/python3 -c "
import sys,re; sys.path.insert(0,'.')
import collect_v2 as c
p='<raw md 绝对路径>'
s=re.search(r'## 摘要\n\n(.+?)\n\n---',open(p,encoding='utf-8').read(),re.S).group(1).strip()
print('ingest:', c.ingest_to_featured_news('<title>', '<url>', s, source='<公众号>', category='<分类>'))
print('ima:', c.add_to_ima_kb('<url>'))
" 2>&1 | tail -12
```

  成功判据：`ingest` 那行出现 `inserted: 1`；IMA 看打印的 `✅ 已添加到 IMA「AI资讯」知识库`（`add_to_ima_kb` 成功返回 `None`，不要拿返回值当失败）。
- **30 秒是脚本调用 lark-cli 的超时预算，不是内容问题**：不要为它去改 `collect_v2.py` 的超时值（改脚本要先征求用户同意），在回执里提一句「脚本推送超时已手工补齐，要不要把超时调长」由用户定。
- **跑完脚本先看后三步各自打了 ✅ 再走补写摘要**：只看到 `raw_markdown_path` 就以为流程全成，会把「表里没记录 / devmaster 没写 / IMA 没导」三件事一起漏掉。

## 改 md 别把文件写空（`open(p,'w')` 先截断）

`execute_code` 里改摘要的常见写法是 `c=open(p,encoding='utf-8').read()` → re.sub → `open(p,'w').write(c)`。**如果先执行了 `open(p,'w')` 再 read，文件当场被截成 0 字节**（`w` 打开即截断），后面 `re.sub` 匹配不到、写出空串，md 就没了——表格里摘要看着正常，本地 md 变空，之后每次检索都对不上。

- **铁律**：一个文件只 open 一次做读，写用 `with open(p,'w') as f: f.write(new)`，且 `new` 一定是从**已读出的变量**算出来的；不要在同一个 cell 里既 `open(p,'w')` 又 `open(p).read()`。写完立刻 `ls -la` 看字节数不为 0 再继续。
- **`check_summary_facts.py` 打印「没有摘要可检查」= 假绿**：这是 `## 摘要` 段整段不见了（文件被清空/结构被破坏），不是「0 个数字通过」。看到这行就停下查 md 大小、别往下写表，更别把它当核对通过写进回执。
- **写空了怎么恢复（已实操）**：别手工拼正文，用抓取器重造——import collect_v2，`a = c.fetch_article(url)`（返回 dict：`title / author / source_name / content / url`）→ `md = c.create_markdown_content(a['title'], a['author'], url, 摘要, a['content'])` → 写回原路径。摘要从上一步存下的 `upd*.json` 里取（`json.load(...)['update_records'][rid]['description']`），不用重写一遍。重造后 `read_file` 看前 20 行确认「# 标题 / 作者 / 来源 / ## 摘要 / ## 正文」顺序，再跑一次 `check_summary_facts.py`（应出现「N 个数字全部能在正文中找到」），并核对表格里那条 `description` 长度没变。**devmaster 已写的条目不用重发**（externalId 幂等，摘要长度也没变）。
- 这类事故要在回执里如实说一句「写回时把 md 清空过一次，已从原文重新生成并回读确认」——一句话就够，不要吞掉。

## 坑：og:title 被塞进整篇正文（标题变成 1000+ 字）

微信偶尔返回这种页面：`og:title` 不是标题而是「标题 + 全文」，`meta author` 为空，账号名只在页面 JS 里（`nick_name: 'xxx'`）。后果一条接一条：md 文件名超长、H1 撑爆、飞书 title 落成 1000+ 字的整篇正文、devmaster 入库 422（`items.0.title Invalid input`）。

- **查重那步 curl 已经拿到页面，顺手量一下 `og:title`**：长度 >40 或含换行就是这种脏页面——**这时先别跑 `collect_v2.py`**。跑之前去改标题，等于表里那条、md 文件名、devmaster 三处全都要返工；先看准了再决定是手工走 [references/manual-ingest.md](references/manual-ingest.md) 补录，还是跑完脚本立刻按下面三步修。
- **跑完 `collect_v2.py` 立刻看 title**：`len(title)>40` 或含 `\n` 就是中招。真标题就是第一行（`\n` 前那句），作者/来源取 JS 里的账号名——两种写法都见过：`var nickname = htmlDecode("xxx")` 与 `nick_name: 'xxx'`，两个都 grep 一遍（`grep -oE "var nickname = htmlDecode\\([^)]*\\)|nick_name: '[^']+'" art.html`）；这种页面 `meta author` 为空，别再拿 `author` 字段当账号名。
- **md 要重建头，不是只改 `#` 行**：这种稿子的正文被挤在 H1 与 `**作者**` 行之间，单改 `# ` 会留下全文堵在头部。按「`#` 标题 / `**作者**` / `**来源**` / `---` / `## 摘要` / `---` / `## 正文`」整份重排；重建后先 `read_file` 看前 40 行确认顺序（摘要在前、正文在后），再改写摘要。
- **三处一起改**：md 改名（`2026-…_<真标题>.md`）、飞书 `+record-batch-update` 改 `title`/`source`/`description`、再单独调一次 `ingest_to_featured_news(...)` 补 devmaster（同 URL → 同 externalId，不会写重）。前两步做完再做第三步，否则 422 还会再来一次。
- **修法是手工三处改，不要在没问过用户之前去改 `collect_v2.py` 加标题守卫**：脚本改动要先征求用户同意；可以在回执末尾提一句「要不要加个标题超 40 字就取首行的守卫」，等答复再动。

## 写入 devmaster 精选资讯库（2026-12-25 新增）

流程第 5 步：飞书推送成功后，把同一条记录写入 devmaster 的精选资讯库。

- 接口：`POST https://devmaster.cn/api/featured-news/ingest`，`Authorization: Bearer $FEATURED_NEWS_INGEST_TOKEN`（token 在 `news-collect/.env` 的 `FEATURED_NEWS_INGEST_TOKEN`）。
- 发 1 条 `items[]`：`externalId`（`news-collect:` + url 的 sha1 前 16 位，**按 URL 幂等**：重复提交返回 `inserted:0, skipped:1`，不会写重）、`title`、`url`、`description`(摘要)、`source`(公众号名)、`category`。`tool` 字段可选，脚本目前不带。
- 只读不改：由 `collect_v2.py` 的 `ingest_to_featured_news(title, url, summary, source, category, tool="")` 负责，返回 `(ok, result)`。失败只打印 `❌ devmaster 入库失败 …`，**不会中断流程**（飞书与 IMA 已写完，退出码仍为 0）。
- `--no-push` 时不写 devmaster。
- 手工补写：`ingest_to_featured_news(...)` 可直接 import 后调用；成功输出形如 `{"code":0,"msg":"success","data":{"received":1,"inserted":1,"skipped":0}}`。
- 口径：**飞书表与 devmaster API 两条都保留**（用户 2026-12-25 确认），不要为了“去重”删掉其中任何一条。注意 devmaster 侧已有从飞书表同步的记录（id `reczz…`），本接口写入的是 `api:<externalId>`，同一篇在列表里会同时存在；接口只按 externalId 幂等（重发 skipped:1），没有删除/更新接口；测试残留或重复条目用户已明确「重复没关系」，不用清理、也不用找后端删。
- ⚠️ **外部写入的验证顺序**：先用 `GET <collection>` 看列表里是不是已经有同一来源的记录（本例里 97/100 条 id 是飞书 record_id），再确认去重键（只用 externalId，不按 url）与有无删除接口（本接口只有 `OPTIONS, POST`）。**没有删除接口时不要拿假条目或真文章做端到端测试**——写进去就回不来；幂等性只需用同一 externalId 重发一次验证（`inserted:0, skipped:1`），不要真写一条新记录。

## 输出示例

### 基础输出（仅飞书推送）
```
🚀 开始处理: https://mp.weixin.qq.com/s/...
============================================================

[1/5] 抓取内容...
✅ 抓取成功: 🦞 写作、排版、发布一条龙...
   作者: AI工具进化论

[2/5] 生成摘要...
   使用 GLM 生成摘要...
   生成摘要完成 (156字)
✅ 摘要生成完成 (156字)

[3/5] 创建 Markdown...
✅ Markdown 创建完成

[4/6] 推送到飞书...
✅ 推送成功！

[5/6] 写入 devmaster 精选资讯库（featured-news）...
   ✅ 已写入 devmaster 精选资讯库（externalId=news-collect:…）

[6/6] 添加到 IMA 知识库...
   ✅ 已添加到 IMA「AI资讯」知识库

============================================================
📋 处理结果:
============================================================
{
  "url": "https://mp.weixin.qq.com/s/...",
  "title": "🦞 写作、排版、发布一条龙...",
  "author": "AI工具进化论",
  "summary": "作者分享了使用OpenClaw+Claude Code+wenyan-cli搭建全自动化公众号写作系统的经验...",
  "category": "Agent基建",
  "raw_markdown_path": "/Users/felix/work/github/media-conent/raw/2026-11-18_xxx.md"
}

✨ 完成!
```

### NotebookLM 输出
```
🚀 开始处理: https://mp.weixin.qq.com/s/...
============================================================

[1/5] 抓取内容...
✅ 抓取成功: Harness Engineering详解

[2/5] 生成摘要...
   使用 GLM 生成摘要...
   生成摘要完成 (156字)
✅ 摘要生成完成 (156字)

[3/5] 创建 Markdown...
✅ Markdown 创建完成

[4/5] 上传到 NotebookLM...
   创建 NotebookLM 笔记本「AI 资讯」...
   ✅ 笔记本创建成功
   上传到 NotebookLM...
   ✅ 上传成功

[5/5] 生成 NotebookLM 格式...
   生成 report...
   ✅ report 生成已启动

等待生成完成（约30秒）...
   下载 report...
   ✅ 下载成功
✅ 文件已保存到 /tmp/news-collect_output

[5/5] 推送到飞书...
✅ 推送成功！

[5/5] 添加到 IMA 知识库...
   ✅ 已添加到 IMA「AI资讯」知识库

============================================================
📋 处理结果:
============================================================
{
  "url": "https://mp.weixin.qq.com/s/...",
  "title": "Harness Engineering详解",
  "author": "Friday",
  "summary": "Ryan Lopopolo在伦敦这场演讲里，真正讲透的不是\"code is free\"...",
  "notebooklm": true
}

✨ 完成!
```

## 支持的来源

| 来源类型 | 自动识别 | 支持内容 | NotebookLM | IMA |
|---------|---------|---------|-----------|-----|
| 微信公众号 | ✅ | 标题、作者、发布时间、正文 | ✅ | ✅ |
| 普通网页 | ✅ | 标题、正文 | ✅ | ✅ |
| Twitter/X 推文 | ✅ | 标题、作者、正文、互动数据 | ✅ | ❌ |
| X Article 长文 | ✅ | 完整长文标题、正文、作者、互动数据 | ✅ | ❌ |
| 飞书文档 | ✅ | 标题、正文 | ✅ | ✅ |
| GitHub 仓库 | ⚠️ 半支持 | 页面标题、README；**星标/许可/语言要另取 API** | ✅ | ✅ |
| 微信视频号（`weixin.qq.com/sph/…`） | ⚠️ 半支持 | 作者、帖子文案；**标题拿不到** | — | ✅ |

> ⚠️ IMA 无法解析 X/Twitter 页面（返回 ret_code 220001），Twitter 相关 URL 已自动跳过 IMA 导入。
>
> ⚠️ **表里的 NotebookLM 列已作废**（2026-11-18 停用），只剩 IMA 一列有意义。
>
> ⚠️ **视频号链接是分享短链，不是文章**：抓回来 `title` 就是「视频号」两个字，正文 = 帖子文案（带话题标签、日期、点赞数）。入库后**必须换标题**，否则表里会攒一堆叫「视频号」的行——用文案里的产品/事件名起一个能自解释的标题并加「（<号名> 视频号）」，本地 md 的 `#` 标题与表格 `title` 同时改（`+record-batch-update` 覆盖 title，回读确认）。
>
> ⚠️ **视频号分享页只有文案，没有视频和字幕**：`weixin.qq.com/sph/<id>` 会 302 到 `channels.weixin.qq.com/finder-preview/pages/sph?id=<id>`，页面是 SPA，渲染后只有文案、作者、发布日期、互动数，**没有 `<video>` 元素，也没有字幕或文字稿**。所以别跑 `collect_v2.py` 再让摘要模型编一段（只能复述标题），也别试着下载视频（地址带签名，拿不到）。正确动作是如实说明「只有文案、没有正文」，给用户两个选项：按文案改名入库一条（`description` 明写「短视频，仅有文案，无正文摘要」），或当链接收藏、不入库，由他定。**用户回「备忘收藏」时**：若他把视频文案贴过来，走 `link-archive` 技能的「备忘收藏」双写流程（飞书「备忘收藏」文档 + `~/work/github/media-conent/备忘收藏.md` 最上面），不建表格记录、不导 IMA。
>
> **取文案最快的路径是 bsk（已登录 Chrome，比 collect_v2 不走弯路）**：`bsk session start --no-focus --json` → `bsk navigate "<sph 链接>" --session <id>` → `bsk cooperate sync --session <id> --json` 取 `observation_id` → `bsk evaluate "document.body.innerText.slice(0,800)" --session <id> --observation <obs>`，返回就是「标题/描述、发布日期、作者、赞/转/藏互动数」四行；同页 `document.querySelectorAll('video').length` 为 0（视频源带签名，拿不到也不下载）。用完 `bsk session stop <id>`。`bsk evaluate` 不带 `--observation` 会报错或返回空，别漏这个参数。**bsk 参数形态**：`navigate` 的 URL、`click` 的 ref 都是位置参数（写成 `--url` / `--target` 会报 unexpected argument）；`evaluate` 之前必须先 `bsk cooperate sync`，否则报 `permission_denied: requires the context returned by the latest cooperate sync`（先 sync 再 evaluate，sync 后可带 `--scope page`）。**扫码遮罩**：部分 sph 链接打开先弹一层（observation 里是 `button "关闭"` + 二维码 +「可扫码前往微信观看此内容」），这时拿不到任何元数据——先 `bsk click @e1 --session <id>` 点掉关闭、再 `bsk cooperate sync`，标题、账号名、发布日期、赞/转/藏才出来；仍然是只有元数据、没有正文，照上面的口径拒绝入库并给用户两个选项。

## 配置

### NotebookLM 配置

**CLI 来源**: [teng-lin/notebooklm-py](https://github.com/teng-lin/notebooklm-py)（⭐ 16.8k）— 非官方 Google NotebookLM Python API + CLI。通过 `pip install notebooklm-py` 安装。当前版本 0.3.4，安装在 Homebrew Python 3.14 下。

```python
NOTEBOOKLM = "/opt/homebrew/bin/python3.14 -m notebooklm"
NOTEBOOK_ID = "b08626a7-cda5-4dd2-b0e7-536eafb48274"  # "AI 资讯 V3"
NOTEBOOK_NAME = "AI 资讯 V3"
```

始终使用 NOTEBOOK_ID 而非 NOTEBOOK_NAME。名称匹配经常返回 `No notebook found`，且 `notebooklm list` 输出的 ID 可能被截断导致 `account-routing mismatch` 错误。硬编码完整 ID 是最可靠的方式。

**迁移历史**：87c6e099(V1, 273满) → 8c8a9ffe(V2, 300满) → b08626a7(V3, 当前活跃)。当出现 `Failed to get SOURCE_ID from registration response` 时，说明 source 数量已达上限，需新建笔记本并更新此处 ID。

首次使用前请确保已完成 NotebookLM 认证：
```bash
/opt/homebrew/bin/python3.14 -m notebooklm login
```

### 飞书多维表格配置

```python
FEISHU_BASE_TOKEN = "Tn1vbRQyraNFvAstbqicUlIJnue"
FEISHU_TABLE_ID = "tblXp6DHjQPomXbv"
FEISHU_FIELDS = ["title", "link", "description", "source", "category", "updatetime"]
```

通过 `lark-cli base +record-batch-create` 写入多维表格（不再使用 webhook）。

| 字段 | 数据来源 |
|------|---------|
| title | 文章标题 |
| link | 文章 URL |
| description | 摘要（LLM 生成） |
| `source` | 公众号文章填公众号名称；其他网站填域名；Twitter 填 `@screenName`；飞书文档填"飞书文档" |
| `category` | 分类（**普通 select 字段**，10 个固定选项）：AI 算力 / 模型技术 / Agent基建 / AI软件工程 / 内容创作 / 个人生产力 / 行业应用 / 智能终端 / 其他 / 无匹配类别 |
| updatetime | 当前时间 |

> ⚠️ **作者名必须清洗后再用**：抓取端（defuddle / baoyu-fetch）的 `author` 经常是页面上的按钮文案（`点这里关注→`、`未知作者`）或没解码的 HTML 实体（`营销&amp;交易技术`）。`normalize_author()` 会：解码实体 → 去掉「作者：/文/By」前缀 → 命中引导词（关注/点击/扫码/在看/公众号…）或长度异常就**回退成公众号名**，兜底值本身是脏的（如页面只给「微信公众平台」）则写「未知作者」。**汇报前先看一眼 author 字段，脏值不要照抄进表格和本地 md。**

> ⚠️ **账号名拿不到就写「未知公众号」，标题里别带半角 `|`**：`source` 落 `微信公众平台` 且正文、搜索都查不出账号名时，改填 `未知公众号`——保留这个兜底脏值会污染按来源的统计。标题含半角竖线写进 markdown 表格会被转义成 `\|`（表里显示成 `\|`），入库前换成「：」或全角「｜」，用 `+record-batch-update` 改 title 并回读。

> **分类是怎么算出来的（2026-10-27 起）**：`classify_article()` 先调**主模型**（skill `.env` 的 `OPENAI_*`，与摘要同源）按「**文章主体是什么、想给读者什么**」判类；模型不可用/输出识别不了时，才降级到加权关键词规则（标题命中 ×3、按分类累加、低于阈值返回「无匹配类别」），日志会打 `⚠️ 主模型判类失败…`。
>
> **口径**：判不准**宁可给「无匹配类别」，也不要硬塞 `AI软件工程`**（历史最大偏差来源）。工具上手/玩法教程按**工具所属领域**归（Codex 教程 → AI软件工程；绘本/视频生成 → 内容创作）；Agent 的框架、协议与工具调用、记忆、主动性、多智能体、安全护栏、技能市场 → `Agent基建`；模型自身的发布/训练/评测 → `模型技术`。**职场/组织/人才、融资与资本市场、行业趋势评论 → `其他`**；**第三方报告与平台数据的解读稿**（Stripe / CBRE / 招聘与收入盘点这类「某家平台的数据说明了什么」）同样归 `其他`——通篇是数字与品类拆解也只是行业判断，`行业应用` 只给「某个 AI 应用在具体行业怎么落地」的产品与案例稿；**访谈、播客整理稿、演讲实录（含现场问答）、圆桌、年终复盘、投资人观点这类「评论性稿件」一律归 `其他`**——哪怕通篇在讲 Agent/大模型，也要先问「作者是在描述架构，还是在表达观点」，后者就是 `其他`（这是分类器最高频的误判：看到 Agent 关键词就往 `Agent基建` 塞）；**成品应用**（如销售找人工具、客服 Agent 产品）→ `行业应用`，别因为内部用了 Agent 就归 `Agent基建`；`Agent基建` 只给框架、协议、工具调用、记忆、多智能体这类**基础能力**。**课程 / 教程合集 / 学习路线**（教人怎么用 AI 的资源，如入门课清单、内训材料）→ `个人生产力`：按「读者拿它去干活」判，不按内容里提到的技术栈判。**RAG / 检索工程**（切块、索引、召回、重排、Graph RAG 这类系统做法）归 `Agent基建`；只有通篇在讲 embedding 模型本身的训练与选型评测时才归 `模型技术`——两类内容混在一篇时按主体判，别因为出现「embedding 模型」就把整篇挪走（同一批两篇 RAG 稿，分类器一篇给 `Agent基建`、一篇给 `模型技术`，要人工统一）。**知识资产 / 本体 / 数据研发工程**（把散落材料编译成结构化、可校验的知识库，如 Schema 契约、血缘图、Wiki 编译）归 `AI软件工程`，与上面的「检索链路」分开判：前者在**建知识**，后者在**取知识**。**例外：为 Agent 供料而搭的工程系统**（台账 + 本体/场景图谱 + 工作流 + 场景卡这一整套，目的是让 agent 取到正确的业务上下文）按 `Agent基建` 归——判据是「这套东西是给 agent 用的基础设施，还是知识库自身的建设与治理」；拿不准就看表里同类稿（如本体在搜索运营中的应用）归在哪，前后一致优先于逐篇重判。**组织分工、管理机制、职场访谈**（哪怕通篇在讲 Agent 怎么用）归 `其他`。
>
> **字段性质现场查，别凭旧结论**：`category` / `tool` 现为**普通 select**（2026-10 已取消 AI 字段 `builtin_llm_completion`，脚本写入不会再被重算覆盖）。改值前仍用 `lark-cli base +field-list --base-token <token> --table-id <table> --as user` 确认是否带 `__has_field_extension`：带 → AI 字段，只能汇报回读值；不带 → 可直接 `+record-batch-update` 修正。
>
> **⚠️ 曾经的反面结论已作废**：早期文档说「分类偏差是飞书 AI 字段造成的、别动脚本分类器」——那是错的（当时没现场核字段类型）。现在分类**完全由脚本判定**，偏差就是分类器的问题，**应当去改**。
>
> **改分类口径后要自检**：`/opt/homebrew/bin/python3 ~/.hermes/skills/felix-skills/skills/news-collect/scripts/eval_classify.py <records.md> <raw_dir> N` 回放最近 N 篇，输出「表内分类 vs 新判定」对照，用数据说话而不是靠感觉。

### IMA 知识库配置

IMA OpenAPI 只支持 **URL 导入**（`/openapi/wiki/v1/import_urls`），不支持本地文件上传。IMA 无法解析 X/Twitter 页面（返回 ret_code 220001），代码中已自动排除 Twitter URL。支持的来源：公众号、飞书文档、通用网页等公网可访问 URL。

```python
IMA_KB_ID = "ima_kb_e7ouOFmL"
IMA_CONFIG_PATH = Path.home() / ".config" / "ima"
IMA_API_BASE = "https://ima.qq.com"
```

> ⚠️ **KB ID 已换格式**：IMA 把知识库 ID 从 base64 串（`AGoC…=`）改成了 `ima_kb_xxx`。旧 ID 继续用会返回 `code:220004 invalid knowledge_base_id`——**这不是凭证问题**（凭证好的，空 urls 探针照样回 `code:51`）。查当前 ID：`POST /openapi/wiki/v1/search_knowledge_base`，body `{"query":"","cursor":"","limit":20}`（`query` 空串 = 列全部），取 `kb_id` / `kb_name`；「AI资讯」= `ima_kb_e7ouOFmL`。
>
> ⚠️ **成败只看流程中段那一行**：`[6/6] 添加到 IMA 知识库...` 之后出现 `✅ 已添加到 IMA「AI资讯」知识库` = 成功；出现 `❌ IMA 入库失败(code=…)：… 需人工补导` = 失败（脚本在业务码非 0 时**不会**再打印 ✅，不存在「脚本说成功其实没进库」）。**结果 JSON 无论成败都照常输出——不要拿它当成功凭据**，而 `tail` 看结尾恰好会漏掉那一行。若只想单独确认一次，用上面的 import_urls 探针看 `ret_code`；失败就手动补导（同一份 body，换正确 kb_id），别等用户发现。

## 参数说明

| 参数 | 说明 | 默认值 |
|-----|------|-------|
| `url` | 文章URL（支持多个） | - |
| `--no-push` | 不推送到飞书多维表格，仅输出结果 | False |
| `--summary-length` | 摘要最大长度 | 200 |
| `--summary-engine` | 摘要引擎：glm(默认) / rule | glm |
| `--batch` | 批量处理URL文件 | - |
| ~~`--notebook`~~ | **已移除**（NotebookLM 停用） | - |
| ~~`--format`~~ | **已移除**（NotebookLM 停用） | - |

## 工作流程

### 完整流程

1. **抓取内容** - 自动识别来源类型并抓取
2. **生成摘要** - 默认使用 GLM API，支持 `--summary-engine` 切换
3. **创建 Markdown** - 标准化格式
4. **推送飞书** - 写入多维表格
5. **添加 IMA** - 添加文章 URL 到 IMA 知识库（所有公网 URL 均尝试）

### 标准流程（默认：飞书 + IMA）

0. **按标题查重（必做，先于抓取）**：公众号会把同一篇换个短链重发，`link` 变了 `title` 主体一致（**不是逐字相同**：同篇换号重发时中英文间的空格、全半角标点会被重排，如「AI 数据」↔「AI数据」；比对前先去掉空白与标点再比），而脚本只按 URL 去重。所以先 `+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 60` 扫标题，命中就跳过入库、回执写「已入库过、同一篇」。**漏了这步的代价是事后回滚**：删新记录、删重复 md、向用户解释，还要处理 IMA 里删不掉的那条副本。

> **查重命令怎么选（可靠版）**：`+record-search` 只适合按中文标题片段查——**拉丁缩写（`DSH`、`RAG`）和 URL 常返回 count=0**（分词 + 索引延迟），裸写 `--json` 还会报 `flag needs an argument`（该 flag 必须带值）。所以：
> - 按标题查：`+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 60`，grep 标题片段
> - 按 URL / 短链查：`+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 500 --format ndjson --output ./recs.ndjson --overwrite`，再 `grep "<短链 id>"`——**同一篇换短链重发，只有这一步抓得到**；ndjson 每行带字段名，可直接 `json.loads` 取 `record_id / title / updatetime`
> - `--limit 2000` 不代表覆盖最新：不给 `--sort-json` 时返回的是最早一批，按 URL 查重必须同时倒序排序
> - **别跨篇复用早前落盘的 `recs.ndjson`**：批量处理时那份文件是拉取那一刻的快照，本轮刚入库的记录不在里面——每篇查重前重拉最近 60~80 条（要扫短链就重拉 500 条），否则从第二篇起会把刚收的上一篇当「未入库」，白跑一遍脚本
> - 命中后先核对标题再决定：同标题 + 已在表 = 跳过入库，回执写「已入库过、同一篇」，不重跑脚本
> - **只给了 URL 时标题从哪来**：先 `curl -sS -m 30 -A '<桌面 Chrome UA>' "<URL>" -o art.html`，从 `property="og:title"` 取标题（顺带 `grep -oE 'var nickname = htmlDecode\("[^"]+"\)'` 拿公众号名），去空白标点后与最近 60 条比对——**不能为了看标题先去跑脚本**，脚本一跑就已经入库了。这一步与「拉最近 80 条建表快照」互不依赖，**同一轮并行发两个 `terminal`**（curl 落 HTML + `+record-list --format ndjson --output`），省一个来回；拉快照那次同时把 `record_id / title / category` 打印出来，后面取 recID 不用再拉。
> - **机械查重做两次断言，别靠肉眼扫**：`+record-list --limit 80 --sort-json '[{"field":"updatetime","desc":true}]' --format ndjson --output ./rchk.ndjson --overwrite`，再用 Python 把表内 `title` 与 `og:title` 都过一遍 `re.sub(r'[\s\W]', '', t)`，同时打印**完全匹配条数**和**前 8 字命中的近似标题**。两个都是 0 才跑脚本；有近似命中但标题不完全相同（同名连载、同事件不同号、换标题重发）就先读那条的 `description` 判是不是同篇，别直接当新文章。
> - **`--format ndjson` 必须配 `--output <file>`**：只用 shell 重定向（`> recs.ndjson`）拿到的是**manifest 头**（`records_count` 等），不是逐行记录，`grep` 标题/短链会全部落空。要么加 `--output ./recs.ndjson --overwrite`，要么就用默认 markdown 表 + `grep <标题片段>` 取 recID
1. **抓取内容**
2. **生成摘要**
3. **创建 Markdown**
4. **推送飞书**
5. **添加 IMA**（公众号 / 飞书文档 / 通用 URL；X/Twitter 自动跳过）
6. **回读验证**（每次都要做，别只信脚本的「✅ 推送成功」）：

```bash
lark-cli base +record-search --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" \
  --table-id "tblXp6DHjQPomXbv" --keyword "<完整标题>" --search-field title --as user
```

   刚写入的记录 `record-search` 可能**搜不到**（全文索引有延迟，新记录几分钟内关键词命中 0，别据此判定没建成）——按更新时间倒序列出最近几条，**逐条比对 title，取与本文标题完全一致的那条**：

```bash
lark-cli base +record-list --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" \
  --table-id "tblXp6DHjQPomXbv" --as user \
  --sort-json '[{"field":"updatetime","desc":true}]' --limit 5
```

   ⚠️ **不要用 `--limit 1` 的结果当「刚写的那条」**：排序按 `updatetime`，刚写入的记录可能滞后，第一行往往还是上一篇。后面所有 `+record-batch-update`（description / title / source / category）都必须用**标题核对过**的 recID；标题对不上就只读不写。要一次改多条时用 `update_records` 带多个 recID，写完逐条回读 title + description。

   确认该标题只出现一次（无重复记录），并用回读到的 category / source / updatetime 汇报。

   ⚠️ **回读 `category` 用 `--format ndjson`**：`json.loads` 每行取 `category`（值是 `['Agent基建']` 这样的数组）。默认 markdown 表视图里 select 列有时整列为空，看着像分类没写进去，其实只是表格渲染没带出来——别据此再写一遍分类。

   ⚠️ **`+record-list` 落盘的是 markdown 表格**：select 列的值形如 `["Agent基建"]`、空列为空串。写脚本拿它跟别的值比对前先剥掉方括号与引号，否则「新值 vs 表内值」会全部报成不一致（看着像每篇都变了）。

   ⚠️ **刚写完立刻回读可能还是旧值**（读写传播延迟）：`+record-batch-update` 返回 `ok: true`、紧接着 `record-list` 却仍是改前的 title/category，这是延迟不是失败——等 5~10 秒再读一次（`+record-batch-update` 刚改完 description/category 时，几秒内读到的仍可能是旧值；实测 2~3 秒不够，等 5 秒以上再判）。别据旧值重发一次写请求，那会让汇报自相矛盾（同一字段改两遍）。**`category` 现在完全由脚本判定**（主模型 + 规则兜底，2026-10-27 起；字段已是普通 select，不再有飞书重算覆盖）——所以回读值与脚本日志不一致时，**先查是不是传播延迟**，别归因到「飞书 AI 字段」这个已作废的说法。分类与文章主题明显不符就是真判错，一句话点出并给建议值，能判定的直接改、回读。**关键词是分词模糊匹配**：拆成短词（如「Agent 评测」）会命中一堆无关记录，必须用**标题原文连空格一起**才是唯一命中；少一个空格就查不到（`为什么我们需要Agent评测` → count=0），别据此判定记录没建成。

7. **摘要质量门（发回执前必过）**：脚本摘要只是初稿。逐篇自检三问——说得出「是什么 / 怎么做 / 效果多少」吗？有具体数字、版本、条目名吗？清单与多观点稿点到具体条目了吗？任一不过就地重写本地 md 的 `## 摘要` **和**表格 `description`（详见「摘要过薄」一节），再发回执，不要照抄脚本输出。工程长文、访谈、多框架对比这三类最容易只写出「旨在解决 A、B、C 等挑战」而一个数字都没有。

   ⚠️ **反向也要查：摘要里的数字是不是原文的**。脚本会把「像那么回事」的精确数字写进摘要——准确率从 60% 提到 90%、拿过某个奖、某个名次——而原文根本没有。规则：**摘要里每个数字、奖项名、机构名、产品版本，都要在本地 md 里 grep 一次**（`grep -nE '60%|90%|<奖项名>' <md>`），查不到就删掉换成原文真实指标；宁可少一个数字，不可留一个编的。发现已写进表的，`+record-batch-update` 覆盖 `description` 并在回执里明写「原摘要某数字原文无据，已替换」。

   **机械回检用 `scripts/check_summary_facts.py <raw.md>`**：它把「## 摘要」里的每个带单位数字（%、倍、亿、美元、秒…）拿去「## 正文」核对，列出找不到的那些并给上下文；退出码 1 = 有编造，必须改完再写表。改完摘要重跑一次到退出码 0，再发回执。这条只覆盖**数字**，奖项/人名/机构名仍要自己 grep。

   ⚠️ **「N 个数字全部能找到」先看 N**：N=0 说明它一个都没认出来，是**假绿**不是通过——千分位逗号（`6,400`）、`pp` / `ms` / `MiB` / `Token` / `B` 这类单位不在它的词表里；数字与单位间带空格（`500 毫秒`）、写成中文数字（`一万条`）同样认不出；**围栏代码块里的数字**（示例 JSON、阈值样例、配置片段）整块不参与比对，写在代码块里的阈值（`0.87` / `2.05`）它一个都不认。**N 明显少于摘要里实际数字个数（摘要写了七八个、它只认出 2 个）也是假绿**，认出的两三个通过不代表其余没编。这次仍要按摘要逐个数字人工 grep 原文（`grep -nE '6,?400|125|4\.65|43\.8' <md>`），核对后再写表。脚本绿只当辅助，数字以人工 grep 为准；顺带核对一遍量纲（`125 毫秒` vs `125ms`、`<5MiB` vs `不到 5MiB`），摘要与 md 写法要一致。

   ⚠️ **正文写中文数字、摘要写阿拉伯数字也算「找不到」**：`check_summary_facts.py` 是字符级比对，原文写「三万五千 token」而摘要写「3.5 万 token」会报缺失——把摘要改回原文的说法（「约三万五千 token」）即可，不要因此改正文，也不要以为脚本坏了。**量级写法同理**：原文 `10,000 个` 就写 `10,000 个`，写成 `1 万个` 会被判缺失，别为了行文顺手换算。

   ⚠️ **年份/简称同样照原文写法**：原文写「27 年」「26 年」（省掉世纪）时，摘要写成「2027 年」「2026 年」会被判缺失——按原文写成「27 年」，或绕开年份换说法（「预计明年」）。

   ⚠️ **主语归属也要核**：脚本常把「背景里提到的公司或产品」写成发布方——原文前一段在讲 Anthropic 的 Claude Motion，后一段讲 OiiOii 上线同类功能，摘要开头就变成「Anthropic 推出 OiiOii Motion」。规则：摘要里每个「谁发布 / 谁做了 / 谁宣布」，都要在原文里找到**同一主语的句子**；两个产品/公司同时出现时各写一句，不要合并成一个主语。同类高发场景：同一赛道两家先后发布、大厂被当作创业公司产品的背书、文章开头用某巨头举例而主体是另一家。

8. **分类门（回执前先判体裁，再看主题）**：体裁一分就先落类——播客 / 访谈 / 演讲实录 / AMA / 圆桌 / 闭门讨论（含「N 条信号」「N 个预判」这类多嘉宾观点汇编）/ 投资人观点、组织与职场观察 → `其他`；**「播客精选 / 播客总结」型日更翻译号（如「晚点再听 LaterCast」这类每天挑一期播客出总结的号）同样归 `其他`**：哪怕通篇是 Agent 产品清单、估值与融资数字，也只是转述嘉宾观点，脚本常凭「个人生产力 / Agent」关键词误判成 `个人生产力` 或 `Agent基建`，判完在回执前改掉；识别信号：标题是「前 X 负责人讲清 Y：A、B、C 有何不同」这种访谈式标题、正文末抬原视频链接与嘉宾名，脚本多半给 `个人生产力`——是访谈/播客总结就改 `其他`；**这是脚本判错的高频款，按硬规则执行：摘要开头写成「（播客总结稿…）」而 `category` 还不是 `其他` 就是漏改，两者同一轮一起改掉，回执前自查一遍**；**闭门讨论那类特别容易被带偏**：正文里满是 ARR、token 账单、定价、Agent 调用量这些商业数字，读着像行业分析，但作者是在转述一群人的判断而不是讲某个应用怎么落地，仍归 `其他`（`行业应用` 只给「某个 AI 应用在具体行业怎么落地」的产品与案例稿）；**对他人长文的解读稿同样算这一类**：媒体转述某投资人的行业预测、某高管演讲的读后感、某本书/某篇博客的导读，哪怕通篇在谈行业趋势与公司兴衰，也归 `其他` 而不是 `行业应用`——判据是「作者在表达判断，还是在讲某个应用怎么落地」；识别信号：标题是「跨年必读 / 某大佬转发 / 某某讲了什么」这类转述式说法、正文满是「他贴出」「某某说」的引述句（典型：把硅谷投资人的年度长文译成中文）——脚本看到模型名与数字就给 `模型技术` / `Agent基建`，一律改 `其他`，摘要开头标「（对某某长文的中文解读稿，观点与数据均为作者引述）」；**作者本人的方法论 / 经验总结 / 观点稿同样归 `其他`**——讲「AI 项目该怎么交付、怎么验收、怎么算数」这类做法与主张的稿子（文末常带课程或专栏推广），脚本会因「落地 / 交付 / 行业 / FDE」关键词给 `行业应用` 或 `模型技术`，一律改 `其他`，摘要开头标「（从业者方法论观点稿，文末有作者专栏推广）」；**投研团队的年度预测 / 「N 条预测」「N 条判断」类观点汇编也归 `其他`**（脚本常按模型名给 `模型技术`），摘要开头标「（××团队的年度预测合集，属观点汇编，非实测数据）」；课程 / 教程合集 / 学习路线 → `个人生产力`；已上线成品应用 → `行业应用`；本体 / 知识工程 → `AI软件工程`；剩下的才按技术主题分。分类器见到「Agent」「模型」关键词会一律塞 `Agent基建` / `模型技术`，与体裁不符就 `+record-batch-update` 改掉、回读，回执里一句话写明改成了什么。

   **回执前 10 秒机械核对（三问，任一命中就把 `category` 改成 `其他`）**：
   - 摘要开头是「播客总结稿 / 访谈整理稿 / 演讲实录」？→ `其他`。哪怕嘉宾讲的是 Claude 用法、Agent 架构、团队管理，脚本给 `个人生产力` 或 `Agent基建` 也要改（这是最高频的漏改：文章主题看着像方法论，体裁其实是转述别人的观点）。
   - 正文是在翻译/导读**别人的**博客或长文（含投资人年度预测、「某大佬说了什么」）？→ `其他`，摘要开头写「（对某某长文的中文翻译稿，观点与数据为原文作者）」。翻译稿不是行业分析，别因为里面有行业数字就留 `行业应用`。
   - 年终盘点、个人感悟、N 条观点汇编？→ `其他`。

   判据只需两步 grep：摘要首句有没有括号体裁标注；正文末尾有没有「原视频 / 原文链接 / 嘉宾：xxx」。有其一就是转述稿，落 `其他`。

   **拿不准主题归属时，先看表里同类文章怎么归**：`+record-list --limit 60` 里 grep 相似主题的 title，读它的 `category`，保持同一主题在同一张表里归类一致（例：本体 / 知识工程 / RAG 落点相近，先确认前几篇归在哪，再决定要不要改）。单篇判错的代价是一次改值，同类前后不一致的代价是整张表无法按类别检索。

> ⚠️ Wiki 同步已从收集流程中移除，改为每日例行维护任务（21:00）统一批量同步。

### 单篇入库的交付汇报格式

> **照抄模板**：[templates/single-article-receipt.md](templates/single-article-receipt.md)（标题 + 一段摘要 + 一行落盘 + 最多两句相关，整条 ≤ 15 行）。

**用户定的粒度：结论 + 要点，整条 3~6 行**（他明确抱怨过「对话里显示太多、占屏幕空间」）。**整条回执含标题控制在 15 行以内**——超过就是又写成了报告。一次处理完只回一段，按这个顺序（飞书**不支持 markdown 表格渲染**，用 emoji + 加粗列表，不要贴表格）：

1. **标题**——只写标题，**不附文章链接**（用户 2026-10-29 明确要求：入库回执的飞书消息里不要再出现链接。链接只落表格 `link` 字段与本地 md 的 frontmatter，不在聊天里重复）
2. **摘要**：3~6 行，留住关键数字、做法、结论；脚本摘要偏薄就补写，并把补写版回填表格 `description`

   ⚠️ **摘要段用连续短句，不要拆成加粗 bullet 清单**：每个 bullet 在飞书里都独立换行，三五条一带加粗就把整条回执顶到 20 行以上——摘要「3~6 行」的意图是「读起来像一段话」，不是「列六个条目」。**整条回执里的加粗 bullet 总数硬上限 3 个**，超了就把后面的压成一句话；需要展开的清单留给用户追问。

   发出去前**数一遍屏幕行数**（在飞书里按换行估算，不去数字符）：标题 + 摘要 + 落盘回执 + 与你相关的点，**超过 15 行就砍「与你相关的点」的展开部分**，只留一句结论。这一条最容易失守——连续处理十几篇时，每篇都「多说一句」，用户看到的就是刷屏。
3. **一行落盘回执**：`📄 本地 md 已存 ｜ ✅ IMA「AI资讯」已入库`（IMA 失败就改成 `❌` 并说明需人工补导；路径不必贴全，除非用户追问）
4. **对不上的地方**：标题、来源、分类与主题明显不符时一句话点出 + 建议值（改过的写清改了什么）
5. **一句「与你相关的点」**：挂到用户当下在做的事上（日报口径、会议表、提醒、Hermes 自身配置），没有就省略。**硬上限两句、不分成小标题/加粗列表**：这一段最容易膨胀成“三条建议 + 一个行动项”，把原本 3~6 行的回执撑成一篇报告，违背用户定的粒度；要展开就等用户追问。
>
> ⚠️ **建议先过一遍「用户有没有这个场景」，没有就明说用不上**：文章再热，落到用户身上也可能是负收益（个人用不到的高并发方案、把登录态同步到云端的便利、需要整队人一起换的协作平台）。这种情况下写一句「这条你用不上，先别碰」+ 一句原因，比硬凑一个行动项可信得多；反过来，能用的就落到一条可执行的命令或一页纸动作（加一条巡检命令、在规范里加一段），不要停在「值得关注」。判断依据是他的角色（4 人技术团队负责人 + 30 人单位的技术保障）和现行约束（凭据不外流、内网优先、模型能力边界），不是文章的热度。

> ⚠️ **连续同题批次别复读同一条建议**：用户一口气发来一串链接、其中多篇讲同一件事（限流、调度、上下文、十倍目标这类）时，第 2 篇起不要再给同一条「与你相关的点」——先点一句「这是本周第 N 篇讲 X」，并一句话说清两篇的分工（谁讲原理、谁讲落地，如「和上次那篇是同一个问题的两端：一个做客户端压缩、一个做服务端切实例」），然后把建议换成**比上一篇更靠后的一步**（上一篇说「加校验」，这篇就落到「具体加哪一条」）；想不出更靠后的一步就整段省略。同一句建议连发三遍，用户会当噪音跳过，连带把真正有用的那条也跳过。

> ⚠️ **回执里不写 `record_id` / `source` / `category` / `updatetime`**（用户 2026-10-30 明确要求，示例如「📌 record_id / 📰 source / 🕗 updatetime」这类清单全部去掉）。这些事实仍然要**回读核对**，只是不往聊天里贴——需要时用户会追问。

> ⚠️ **同一事件被多个公众号写，不是重复入库**：不同账号的解读角度不同（一个讲概念、一个讲上手），各入库一条，但回执里点一句「这是该事件的第 N 篇（前一篇是谁家/什么角度）」；只有**标题与正文几乎相同的转载、洗稿**才跳过不入库；**同一原始出处被不同号编译**（同一篇博客、演讲或报告，两家各写一篇导读/翻译）也跳过新建：判据是两篇是否指向同一个外链或原作者原文、核心数字与分节结构是否雷同——是就把后一篇**新增的细节**以「## 补充：<来源号> 编译版新增」追到原 md 末尾，不覆盖原摘要、不新建表格记录，回执写「同一原文的另一版编译，已补进原 md」。**同一作者、同一系统的后续篇（开源、复盘、下篇）不算重复**，各入库一条并在回执写「第 N 篇（前一篇角度是 X）」。
>
> **标题查不出「换号重发」时，按正文重合度判**：同一位作者把同一篇投给两个号时，标题会被改写（甚至完全换一句），`title` 与 `link` 双双不同，标题查重必然漏。判法：两个 URL 各 `curl` 落盘 → 正则取 `id="js_content"` 到 `<script` 之间的正文 → 去标签 + `html.unescape` + 去空白 → 按段落切（每段 >25 字），统计「A 的段落有多少段的开头 40 字不在 B 里」。重合度 ≥ 8 成即判同一篇，**不要新建记录**。此时用 `+record-batch-update` 也不合适（摘要不该被改写），正确动作是：把重发版**新增的实操细节**以 `## 补充：<来源号> 重发版新增` 一节追到原 md 末尾，回执写「已入库过、重发版，新增细节已补进原 md」，并给出原记录的入库日期。追写时用 `patch` 拿正文最后一句当锚点：微信 md 里同一张 gif / 图片 URL 常在开头和结尾各出现一次，拿它做 `old_string` 会报 `Found 2 matches`，带上一句正文就唯一了。判重前先看作者名与产品主体是否一致——这两项相同而正文重合度高，基本就是重发而非「同事件不同角度」。跨源去重是日报汇总阶段的动作，入库阶段不做。
>
> ⚠️ **跑脚本前先按标题查重——URL 不同不等于新文章**：公众号会把同一篇文章换个短链再发一次（同号重推、或被别的号转载），`link` 变了而 `title` 主体一致（**不是逐字相同**：同篇换号重发时中英文间的空格、全半角标点会被重排，如「AI 数据」↔「AI数据」；比对前先去掉空白与标点再比）。脚本只按 URL 去重，遇到这种会照常入库、产出同标题两条。所以**每次跑 `collect_v2.py` 之前**先 `lark-cli base +record-list --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" --table-id "tblXp6DHjQPomXbv" --as user --sort-json '[{"field":"updatetime","desc":true}]' --limit 60` 按标题扫一遍（刚入过的一定在最近几十条里），命中就跳过入库、回执写「已入库过、同一篇」。
>
> 已经建重了要回滚：**保留摘要更全的那条**（通常是最早入库、后来补写过的那条），删新记录 `lark-cli base +record-delete --base-token <token> --table-id <table> --record-id <recID> --yes --as user`（**flag 是单数 `--record-id`；写成 `--record-ids` 不会删掉，必须删完回读确认该标题只剩 1 条**），再删掉重复的本地 md（按日期前缀 + 标题找，只留一份）。IMA 侧按 URL 导入、无删除接口，同篇重推会在知识库里多一条副本——如实告诉用户「IMA 需手动删一条」，不要声称已清理。

别写「正文已保存」这类无信息量的句子。

> ⚠️ **回执里出现的数字（门数 / 条数 / 版本号 / 参数）必须回原文核对一遍再写**：写摘要时看到的「36 门」，到回执里不能变成「32 门」——凭记忆复述数量是这类回执最容易被抓到的错，用户会直接对照原文。**发回执前把要写的每个数字在本地 md 里各 grep 一次**（如 `grep -nE '门课|36|32' <md>`），看着原文抄、不要凭上一段摘要复述；四个数字以上就先在 md 里列一行清单再写回执。拿不准就写成「三十多门」「近 140 条」这类不精确表述，**不要猜一个精确数**；发现已经写错，下一条回复里一句话更正，不要装作没发生。摘要段吃掉大半预算时，把「与你相关的点」压成一句或直接省略，**不要把回执撑成一篇报告**；清单/合集类文章在第 2 条里紧凑列条目。

> ⚠️ **每篇入库都要单独回执，不许合并、不许漏**：同一轮里还干了别的事（改脚本、跑评估、建提醒）时，也要把每篇的回执发出去——从用户视角，漏掉的那篇就是「没收集」。回执按上面的 4 段格式，不能只写标题、也不能省掉落盘回执那一行。
>
> ⚠️ **跑完脚本不等于这篇做完了——被打断也要补完**：脚本一跑完，记录已经进表、IMA 也可能已导入，但摘要往往还是初稿。这时用户发来下一条链接或新指令打断，**先把上一批的「补写摘要 + 回读 + 回执」做完，再处理新的**：剩下的是一条薄摘要记录加一份没有正文的本地 md，事后没人知道它没收尾（用户只会觉得「这篇没好好收」）。多篇批量时把待补清单写进会话，逐条划掉再收尾。
>
> ⚠️ **前台脚本被新消息打断会自动转后台，别重跑**：`collect_v2.py` 跑到一半用户发来新链接时，工具会返回 `yielded_to_background` + `session_id`，进程仍在跑。**先用 `process_manage(action='poll', session_id=...)` 取它的结果**（通常几秒就结束，输出里带 `raw_markdown_path` 和标题），再处理新的链接。**重跑一次会在表里多一条同标题记录**——而这篇的摘要还没补写，两条都成了半成品。取到结果后按正常流程补摘要、回填、发回执，回执里说明「上一条被打断，已补完」。
>
> ⚠️ **`+record-list --format json` 不是「记录数组」**：它的 `data.data` 是**二维行数组、没有字段名**，按 `title`/`record_id` 取值全部落空，看着像「表里没这条」。要按标题核对就用默认 markdown 表（`grep <标题片段>`）或 `--format ndjson`（每行一个带字段名的对象）。
>
> ⚠️ **用户说「这个没收集 / 这个没处理」时，先定位他指的是哪条消息，再核实，别重复入库**：他往往是**回复**某条旧消息说的，消息 id 就在你收到的这条上。取被回复的那条：`lark-cli im +messages-mget --message-id "<本条消息 id>" --as user` → 返回里的 `reply_to` 即被回复消息的 id → 再 mget 那个 id，拿到其中的链接。核实两处：表格用 `+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5` 看最近几条；IMA 用 `get_knowledge_list`（body `{"knowledge_base_id":"ima_kb_e7ouOFmL","cursor":"","limit":20}`）列表。**两处都有 = 已入库但漏了回执，如实说明并补回执；确实缺才重跑脚本**。

### 检索历史入库文章（回答「之前收过关于 X 的文章」）

用户问「之前收集的文章里有没有关于 X 的」「最近一个月关于 Y 的文章」时，别去全文搜本地 `raw/`，直接查飞书表——它是唯一的索引层。

```bash
# 1) 全量导出为 ndjson（markdown 格式 --limit 上限 200，ndjson 可到 2000）
lark-cli base +record-list --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" \
  --table-id "tblXp6DHjQPomXbv" --as user --limit 2000 \
  --sort-json '[{"field":"updatetime","desc":true}]' \
  --format ndjson --output ./allrec.ndjson --overwrite

# 2) 用 Python 按日期切片 + 多关键词匹配 title/description
#    row 字段：title / description / link / source / category / updatetime / record_id
```

要点：

- **关键词要覆盖同义词与英文**：问「数学」时同时试 `数学|定理|证明|Lean|形式化|猜想|IMO|奥数|AlphaProof`，只搜一个词会漏一半。
- **短词会误命中**：「证明」也会命中「交付流程证明」「验证」类文章，命中后读 `description` 再筛，别直接当结果汇报。
- **先报覆盖范围再报命中**：「近一个月共 187 条，命中 5 篇」比只丢 5 个标题可信；`oldest` 字段能告诉你 2000 条覆盖到哪一天，超出范围要按 `--offset` 分页。
- **召回后按主题归堆而不是按时间堆叠**：分「平台侧进展 / 组织侧动作 / 工程外溢 / 产业判断」这类线，再给时间线，用户才能看出趋势。
- **用户追问「发我链接」再从 `link` 字段批量取**（回执不带链接，是本技能的默认口径）。

### 摘要引擎三级降级链

降级顺序：**GLM → deepseek-v4-flash → 规则摘要**。每个 LLM 超时 60 秒。

| 引擎 | 配置来源 | 模型 | 触发条件 |
|------|---------|------|---------|
| Hermes 主模型（第1优先） | `news-collect/.env`（OPENAI_*） | deepseek-v4.1-flash | 默认 |
| deepseek-v4-flash（第2优先） | `news-collect/.env`（DEEPSEEK_*，回退 `~/.hermes/.env`） | deepseek-v4-flash | GLM 超时/报错/返回无效内容 |
| 规则（兜底） | 内置 | — | 两个 LLM 都失败 |

**已知故障模式**：

| 故障 | 症状 | 处理 |
|------|------|------|
| GLM 超时 | `HTTPSConnectionPool: Read timed out` | 自动降级到 deepseek-v4-flash |
| GLM 输出分析过程 | `⚠️ GLM 返回无效内容，尝试 deepseek-v4-flash...` | 自动降级到 deepseek-v4-flash |
| GLM 返回 `None` | `TypeError: object of type 'NoneType'` | 自动降级到 deepseek-v4-flash |
| GLM 配额耗尽（如 code 1310「已达到每周/每月使用上限」） | `Error code: 1310/429` | 自动降级到 deepseek-v4-flash；有明确重置时间，重置后自动恢复 |
| deepseek-v4-flash 也失败 | 极少见 | 降级到规则摘要 |

**无需手动干预**——脚本已内置三级降级。如需强制使用规则引擎：

```bash
/opt/homebrew/bin/python3 scripts/collect_v2.py <URL> --summary-engine rule
```

### 摘要引擎认证失败

脚本的摘要引擎动态读取 `~/.hermes/config.yaml` 中的模型配置：

```python
model.base_url   → API endpoint
model.api_key    → 鉴权密钥
model.default    → 模型名称
```

**症状及原因：**

| 错误 | 原因 | 处理 |
|------|------|------|
| `⚠️ IMA 知识库添加失败: HTTP Error 401: Unauthorized` | API key 无效/过期。**注意**：脚本报告"HTTP 401"，但实际 API 错误码是 `code: 200002, msg: "skill auth failed"` | 更新 `~/.config/ima/api_key` 为有效的 key |
| `返回错误 (429)` | 速率限制/余额不足 | 充值或等待 |
| `余额不足` | 账户余额用完 | 到对应平台充值 |

**⚠️ 401 误诊提示**：`collect_v2.py` 报告 `HTTP Error 401: Unauthorized`，但实际 API 返回的可能是 `code: 200002 skill auth failed`（凭证过期），而非标准 401。遇到连续 401 时，先手动测试确认真实错误码：

```bash
curl -s -X POST "https://ima.qq.com/openapi/wiki/v1/import_urls" \
  -H "Content-Type: application/json" \
  -H "ima-openapi-clientid: $(cat ~/.config/ima/client_id)" \
  -H "ima-openapi-apikey: $(cat ~/.config/ima/api_key)" \
  -d '{"knowledge_base_id":"ima_kb_e7ouOFmL","urls":[]}'
```
返回 `code:51`（URL 列表为空）= 认证正常。返回 `code:200002` = 凭证已过期，需用户重新获取 API Key 更新 `~/.config/ima/api_key`。

**诊断**：从 config.yaml 中提取配置并测试：

```bash
# 读取当前配置
grep -A4 '^model:' ~/.hermes/config.yaml

# 直接用 curl 测试（替换为实际值）
curl -s "$(grep 'base_url' ~/.hermes/config.yaml | head -1 | awk '{print $2}')/chat/completions" \
  -H "Authorization: Bearer $(grep 'api_key' ~/.hermes/config.yaml | head -1 | awk '{print $2}')" \
  -H "Content-Type: application/json" \
  -d "{\"model\":\"$(grep 'default:' ~/.hermes/config.yaml | head -1 | awk '{print $2}')\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}"
```

**修复：**
1. 更换 `~/.hermes/config.yaml` 中 `model.api_key` 为有效的 key
2. 或切换 provider（修改 `model.provider`、`model.base_url`、`model.api_key`、`model.default`）
3. 注意：Hermes Agent 本身可能走另一条鉴权路径（如环境变量或 providers 配置），config.yaml 中的 key 失效时脚本会降级为规则摘要

## 常见问题与解决方案

### 文件名含非法字符导致保存 / 同步失败

标题里的 `\ / : * ? " < > |` 会原样写进文件名，在 Windows、NAS、网盘同步或「另存为」时报「文件名或路径不能包含特殊字符」。`collect_v2.py` 的 `sanitize_filename()` 已统一处理：可读符号换全角（`： ？ ｜ 〈 〉 ＊ ／ ＼`），双引号直接删，控制字符/首尾空格/结尾句点去掉，Windows 保留名（CON、PRN、COM1…）加下划线前缀。

**历史文件不会自己改名**，需要时跑一次（只改非法字符与结尾句点，保留空格，避免整库改名）：

```bash
/opt/homebrew/bin/python3 scripts/fix_raw_filenames.py            # 预览
/opt/homebrew/bin/python3 scripts/fix_raw_filenames.py --apply    # 执行
```

改名不影响飞书记录——多维表格里不存本地路径，回执里的「本地 md 已存」按文件名说即可。

### GitHub 仓库链接：脚本抓到的标题、作者不可用

**用户常只发 `owner/repo`（不带协议和域名）**：直接拼成 `https://github.com/<owner>/<repo>` 再跑脚本，不要反问要完整链接。

**跑完必须回头改 title 与 source**——这是本技能最高频的漏改项：脚本会把 `GitHub - owner/repo: <英文描述> · GitHub` 原样写进表，看着像入库成功、实际表里多一条英文长标题。只补摘要不改标题，等于没改。

`collect_v2.py` 把仓库页当普通网页抓，结果是 `title = "GitHub - owner/repo: <英文描述> · GitHub"`、`author` 为空、`source` 落 `Github`，摘要也读不出星标/许可证/支持范围。**入库后必须改写**，否则表里会攒一堆英文长标题。

1. 取元数据：`curl -sS https://api.github.com/repos/<owner>/<repo>` → `description` / `stargazers_count` / `language` / `license.spdx_id` / `default_branch`
2. 取 README：`curl -sS https://raw.githubusercontent.com/<owner>/<repo>/<default_branch>/README.md > /tmp/readme.md`
   - **API 返回 null 不代表仓库不可用**：未鉴权的 `api.github.com` 常限流，`json.load` 会抛 `'NoneType' object has no attribute 'get'`。**不要因此放弃入库或改用浏览器**，直接走 raw README；`main` 拿不到就试 `master`。
   - **别用 `| head -120` / `head -c N` 截断目录**：教程/手册类仓库的章节表常在中段，截断后只剩开头几行，摘要就会漏掉下篇。落盘后 `grep -nE '^#{2,4} |^\| \[' /tmp/readme.md` 定位章节区，再用 `read_file` 按 offset 读那一段。
   - **仓库是书 / 文档站 / 教程（README 里是章节目录），摘要按章节结构写**，不要硬套「定位 + 能力条 + 许可证」的产品模板：先写它是什么手册、由谁维护，再按「上篇 N 章各讲什么 → 下篇 N 个专题 → 配套代码/环境门槛」压缩；每章只留机制名（如上下文管理、Agent Infra、断点恢复），不抄章号标题全文。
3. 重写三处：`title` 用「中文可读名：一句话定位（开源·语言）」；`source` 用 `owner`；`description` 写「定位 + 2–4 条能力 + 关键设计 + 部署形态/许可证」——**能力条数比形容词有用**，把支持的工具名、协议名、硬数字列出来
4. 同步本地 md 的 `#` 标题、`**作者**` 与 `## 摘要`，再 `+record-batch-update` 覆盖 title/source/description，回读确认

### 非微信站点（技术博客 / 公司官网 / 个人站点）抓不到正文

> **Open Artifacts 分享页（`openartifacts.net/a/<id>`）是纯 SPA，正文不在 HTML 里但在同域静态文件里**：别开浏览器，按 [references/manual-ingest.md](references/manual-ingest.md) 的「Open Artifacts 分享页」一节取 `doc/tabs/<tabId>.json`，再走同一条流水线。

`tech.meituan.com`、`engineering.<company>.com` 这类 JS/SSR 渲染的站点（个人站点的 `/about` 页同样如此）用 `collect_v2.py` 只能拿到 `<title>`：结果 JSON 里 `"summary": ""`，本地 md 不足 1KB（`## 正文` 下面空着），但**照样会推送一条只有标题的记录**。

**处理（不要重跑脚本，也别开浏览器）**：

1. `web_extract([url], char_limit=80000)` 取 markdown 正文——这类站点通常能完整取回，比浏览器快且不占会话
2. **web_extract 也只拿到壳时（正文只剩站点名、课程/产品导航、页脚），改走浏览器渲染**：`browser_exec` 里 `new_tab(url)` → `wait_for_load()` → 等 2~3 秒 → `js("document.body.innerText")` 取渲染后的正文。datawhale.cn 这类前端路由站点（`/learn/summary/<id>`）就是如此：抓取器和 web_extract 都只回「Datawhale-课程摘要 / 课程来源 / 暂无评分」几个字段。渲染后要**从头重建 md**（标题、摘要、正文全部重写），空壳 md 直接删掉
3. 这类页面抓取器给的 `title` 是站点名（如「Datawhale-学用 AI,从此开始」）、`summary` 为空、`category` 是「无匹配类别」、`source` 为空——**四个字段都要改**，不是只补摘要；标题改成页面里的真实内容名（课程名 / 产品名 + 一句定位）
4. 重写本地 md：`#` 标题去掉站点名后缀（如 `| 美团 · 技术团队`），`## 正文` 换成 web_extract 的内容
5. 按正文重写摘要；**图里的分数不要猜**——正文没给数字就在摘要里写明「具体分数只在图里，正文未给文字数字」
6. `+record-batch-update` 改那条**已有**记录（title/description/source）并回读。⚠️ 表里没有 `author` 字段，payload 带 `author` 会整条 `ok:false`，作者只写进本地 md 的 `**作者**` 行
7. **IMA 那条修不了，也不会自动变好**：IMA 抓的是线上页面、不是本地 md，正文为空时导入的那条在 IMA 里同样是空的；再调一次 `import_urls` 只会在「AI资讯」里**多一条新条目**，旧空条目原地不动。所以先确认正文非空再导；已经导过空条目的，如实告诉用户「IMA 那条可能是空的，重导会多一条」，由用户决定，别悄悄重导。
8. **文件名跟标题走**：改了 `title` 就同步重命名本地 md（`2026-…_<新标题>.md`）并删掉旧文件——文件名是回执里「本地 md 已存」的唯一线索，名字和表里 title 对不上，下次检索会以为没存。

### SPA / Web 应用产品页导致摘要为空或无效

当 URL 指向 SPA（单页应用）或 Web 应用产品页（如 SaaS 工具首页）而非文章时，`collect_v2.py` 抓取到的内容只有 UI 元素文本（按钮、标签、导航等），没有实质性文章正文。GLM 和 deepseek-v4-flash 通常返回极短或无效摘要（如"。"），规则引擎也会产出噪声。

**诊断信号**：
- 摘要长度 ≤ 5 字符，或内容仅为标点/无意义字符
- 抓取阶段"成功"但原始正文极短（仅 UI 文本片段如"登录""生成动画"等）
- `"summary": "。"` 或 `"summary": ""`

**处理流程**：
1. 用 `browser_navigate` 打开 URL，`browser_snapshot(full=true)` 获取页面信息和功能描述
2. 结合页面标题、标语、功能列表、UI 文本等手动撰写产品介绍式摘要
3. 用 `patch` 工具更新本地 Markdown 文件（`~/work/github/media-conent/raw/` 下对应文件）的摘要和正文
4. **改同一条记录，不要新建**：空摘要那条已经写进表里了，再 `+record-batch-create` 会变成同标题两条。用 `+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5` 找到**标题完全一致**的那条的 recID，`+record-batch-update` 覆盖 title/description/source
5. 若连正文也空（见下方「非微信站点」），先把正文补进本地 md，摘要才有依据
6. **告知用户**：说明原记录是空的、已就地补全，现在只有一条

**预防**（未来可加到 `collect_v2.py`）：检测原始正文 < 100 字符且摘要无效时，标记为非文章页面并提示 agent 手动处理，而非静默推送空摘要。

### SPA / Web 应用产品页导致摘要为空或无效

当 URL 指向 SPA（单页应用）或 Web 应用产品页（如 SaaS 工具首页）而非文章时，`collect_v2.py` 抓取到的内容只有 UI 元素文本（按钮、标签、导航等），没有实质性文章正文。GLM 和 deepseek-v4-flash 通常返回极短或无效摘要（如"。"），规则引擎也会产出噪声。

**诊断信号**：
- 摘要长度 ≤ 5 字符，或内容仅为标点/无意义字符
- 抓取阶段"成功"但原始正文极短（仅 UI 文本片段如"登录""生成动画"等）
- `\"summary\": \".\"` 或 `\"summary\": \"\"`

**处理流程**：
1. 用 `browser_navigate` 打开 URL，`browser_snapshot(full=true)` 获取页面信息和功能描述
2. 注意 SPA 页面可能有模态弹窗遮挡交互，需先通过 `browser_console` 隐藏或关闭
3. 结合页面标题、标语、功能列表、UI 文本等手动撰写产品介绍式摘要
4. 用 `patch` 工具更新本地 Markdown 文件（`~/work/github/media-conent/raw/` 下对应文件）的摘要和正文
5. **改同一条记录，不要新建**：空摘要那条已经写进表里了，再用 `+record-batch-create` 会变成同标题两条。用 `+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5` 找到**标题完全一致**的那条取 recID，`+record-batch-update` 覆盖 title/description/source
6. **告知用户**：原记录是空的、已就地补全，现在只有一条

**预防**（未来可加到 `collect_v2.py`）：检测原始正文 < 100 字符且摘要无效时，标记为非文章页面并提示 agent 手动处理，而非静默推送空摘要。

### NotebookLM 上传失败后怎么办？

白天采集时 NotebookLM 上传失败（网络抖动、认证过期等）**无需手动干预**。每日 21:00 的「例行维护」cron 任务（job_id: `60bbd91f0554`）包含维护项 4「NotebookLM 补传失败文章」，会自动：
1. 对比本地 raw 文章与 NotebookLM 已上传列表
2. 补传所有遗漏文章（中文文件名自动转 ASCII 临时文件名）
3. 失败重试 2 次

如连续多次失败，可能是认证过期，需手动执行 `/opt/homebrew/bin/python3.14 -m notebooklm login`。

**⚠️ 双失败死胡同**：如果白天上传失败且夜间维护也失败（如 Google API 侧故障、`notebooklm list` 返回空 Error），该文章会**静默丢失**——再无自动补传机会，直到下次维护巡检（次日 21:00）才可能被检测到。核心信号：维护任务报告 `❌ NotebookLM补传: Google API 侧故障` 或 `notebooklm list 返回 Error`。此时需在「每日工作总结」中报告为异常事项，提示用户该文章仍未同步到 NotebookLM。

### 飞书 Wiki 链接抓取不完整

`collect_v2.py` 对飞书 Wiki 链接（`my.feishu.cn/wiki/`、`waytoagi.feishu.cn/wiki/` 或 `bytedance.larkoffice.com/wiki/`）可能抓取不完整（需要登录态），表现为文件只有十几行、标题为"未知标题"。

**先核对文件规模再判断**：抓完 `wc -l -c <raw文件>` —— 正常文章 200+ 行 / 20KB 以上，只有十几行才是残缺。waytoagi 等知识库 wiki 链接多数能直接抓全，别预设失败去走手工补建流程。

**解决流程**：
1. 用 `lark-cli docs +fetch --doc "<token或URL>" --format json --limit 10000` 获取完整内容
2. 用 Python 清理飞书特殊标签（`<image>`、`<view>`、`<file>`），替换 unicode 转义
3. 手动重建 markdown 文件（带标准 frontmatter：标题、来源、摘要、正文）
4. NotebookLM 上传时，中文文件名可能导致失败，需先 `cp` 为 ASCII 文件名再上传

### 元宝分享链接（`yuanbao.tencent.com/chat/...`）：先拆参数，别急着开浏览器

分享链接形如 `…/chat/<id>?from=WeixinAskAi&askAi=<URL 编码的 JSON>&state=yf_wechat_login`。**`askAi` 参数里就带着原文的 `link`**（通常是 `mp.weixin.qq.com/s/...`），解码即得真实文章地址，直接喂 `collect_v2.py` 就能完整入库——不需要登录、不需要扫码。

```python
from urllib.parse import urlparse, parse_qs, unquote
import json
q = parse_qs(urlparse(share_url).query)
meta = json.loads(unquote(q['askAi'][0]))   # {coverUrl, link, title}
article = meta['link']                       # 用它入库
```

**入库后要对账**：用户可能随后又直接发来那条 `mp.weixin.qq.com` 原文链接。先按标题查最近记录（`+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5`），已在表里就只说明「已入库、同一篇」，**不要再跑一遍脚本建重复记录**。

**`askAi` 参数缺失或解析不出 `link` 时**，才按下面的登录墙流程办：

**症状**：`web_extract` 只拿到站点标题与一句副标题（如「元宝-腾讯旗下全能AI助手」），正文为空；用浏览器打开则是一层全屏「微信登录 / 请扫码」遮罩（VOM 里显示 `L1 modal cover=100%`）。

**规则**：需要登录态的分享页，**不要换 UA、换引擎、反复重试**（每次都是同一个登录墙，白耗时间）。确认后：

1. 保留 bsk 会话并停在目标页（`bsk session start --no-focus` → `bsk navigate --session <id> <url>` → `bsk observe` 确认是扫码页），告诉用户「会话已开着」。
2. 给用户两个选项：**扫码后回一句「已登录」**（我直接读），或**把正文粘贴给我**（走 `collect_v2.py` 之外的补录流程）。
3. **不代扫、不猜正文、不为这类链接建空记录**——宁可这条不入库，也不要拿页面标题编摘要。

### 微信文章抓取失败：页面过大（defuddle 限制）

部分超长微信公众号文章（如 5 万字级别的深度教程）页面大小超过 defuddle 的 5MB 限制，抓取阶段直接报错：

```
❌ 抓取失败: defuddle 调用失败: Error: Page too large (6MB, max 5MB)
```

**诊断信号**：`collect_v2.py` 在 `[1/5] 抓取内容...` 阶段失败，错误信息含 `Page too large`。

**注意**：`--summary-engine rule` 无法绕过此问题，因为失败发生在抓取阶段而非摘要阶段。

**看到 `Page too large` 就手工走下面这条 curl 路径，不要重跑脚本让它自己降级**：脚本的下一跳是 baoyu-fetch，6MB 级页面会在交互模式里起一个 Chrome 然后崩（`undefined is not an object (evaluating 'bgValues.length')`），白等一两分钟还得不到正文。

**首选：curl 落盘 + 解析 `#js_content`**（比开浏览器快，也不占 bsk 会话）

1. `curl -sS -m 30 -A '<桌面 Chrome UA>' "<URL>" -o /tmp/art.html`，即使 6MB 也能拿到
2. 标题取 `property="og:title"` 的 content
3. 正文从 `id="js_content"` 起截一段，`<br>`/`</p>`/`</h*>` 转换行、去标签、`html.unescape` 即得纯文本（一次能出 1 万字以上）
4. 作者常仍为空（无登录态页面不给 `js_name`）：用正文里的「文｜XXX」「XXX 技术团队」署名行兜底
5. **后续别手写记录**：不要重新拼 `+record-batch-create` 的 `fields/rows`（顺序错了会把摘要塞进 source），而是直接复用 `collect_v2` 的函数串起同一条流水线——`generate_summary_with_llm` → `classify_article` → `create_markdown_content` + `save_raw_markdown` → `push_to_feishu` → `add_to_ima_kb`，字段映射与纯文本清洗都由脚本保证。完整步骤与可复制脚本见 [references/manual-ingest.md](references/manual-ingest.md)。

**备选：浏览器辅助抓取**（curl 也拿不到正文时）
1. 用 `browser_navigate` 打开文章 URL
2. 用 `browser_snapshot(full=True)` 获取完整页面快照
3. 从快照中提取标题、作者、正文
4. 手动构建 Markdown（含 frontmatter），保存到 `~/work/github/media-conent/raw/`
5. 用 3 个并行的 `terminal()` 调用完成分发（见下方命令模板）

> ⚠️ **不要用 `execute_code` 做分发步骤**。改用 3 个并行的 `terminal()` 调用。

**分发命令模板（3 个并行 `terminal()`）：**

```bash
# ① NotebookLM 上传（中文文件名先 cp 为 ASCII）
cp "/path/to/raw/中文文件名.md" /tmp/ascii-name.md
/opt/homebrew/bin/python3.14 -m notebooklm source add /tmp/ascii-name.md --notebook "b08626a7-cda5-4dd2-b0e7-536eafb48274"

# ② IMA 导入
curl -s -X POST "https://ima.qq.com/openapi/wiki/v1/import_urls" \
  -H "Content-Type: application/json" \
  -H "ima-openapi-clientid: $(cat ~/.config/ima/client_id)" \
  -H "ima-openapi-apikey: $(cat ~/.config/ima/api_key)" \
  -d '{"knowledge_base_id":"ima_kb_e7ouOFmL","urls":["<URL>"]}'
```

**③ 飞书多维表格推送（lark-cli）：**

```bash
lark-cli base +record-batch-create \
  --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" \
  --table-id "tblXp6DHjQPomXbv" \
  --as user \
  --json '{"fields":["title","link","description","source","updatetime"],"rows":[["标题","URL","摘要","来源","2026-06-24"]]}'
```

> **⚠️ 必须用 `--as user`**（bot 身份缺少 `base:record:create` scope）。字段和值按顺序对应 `fields` 数组。

**超长文章的浏览器提取技巧**：
- `browser_snapshot` 的 `full=true` 对 115K+ 字符文章会截断。改用 `browser_console` + `document.getElementById('js_content').innerText.substring(start, end)` 分段提取。
- 微信公众号文章正文在 `#js_content` 元素中。
- 提取时先测总长度（`.length`），再分多段提取（每段约 12K 字符），避免单次返回过大。
- 构建结构化摘要而非全文保存——超长文章的完整正文不适合塞入摘要字段，改用 frontmatter + 分节要点的方式。

### 规则摘要降级时的噪声问题（已修复）

GLM 降级到规则提取时，微信文章正文开头常含作者行（`作者｜Li Yuan`）、编辑行（`编辑｜郑玄`）等元数据，过去会被直接纳入摘要。

**v2.2 修复**：新增 `_clean_content_for_summary()` 函数，在规则提取前先清洗正文：

1. **行级过滤**：跳过纯名字行（如 `Li Yuan Li Yuan`）、短元数据行（<80字符的作者/编辑行）、阅读器交互文本（`在小说阅读器读本章`）、图片链接、emoji 行
2. **智能保留**：长的元数据+正文混合行（≥80字符）只清除标记部分，不丢弃正文内容
3. **行内清洗**：去除 markdown 格式标记、残留的 `作者｜xxx 编辑｜xxx` 标记
4. **参数优化**：intro 区域从 500 扩大到 800 字符，句子长度限制从 20-150 放宽到 15-200，补充更多句子到摘要

**降级链路**：当前为 GLM → deepseek-v4-flash → 规则摘要。详见上方「摘要引擎三级降级链」章节。

**手动修复已有错误摘要**：如果摘要已经推送到飞书且有问题，可用 deepseek-v4-flash 重新生成摘要并更新 Markdown + 重新推送 webhook：

```python
# 从 news-collect/.env 读取 DEEPSEEK_API_KEY / DEEPSEEK_BASE_URL（回退 ~/.hermes/.env）
# base_url: https://api.deepseek.com, model: deepseek-v4-flash
```

### 作者字段单点瑕疵（正文正常，只有作者缺失或未解码）

抓取到的标题、正文、摘要都正常，只有本地 md 的作者行出问题：`**作者**: 未知作者`（解析失败），或含未解码的 HTML 实体（`营销&amp;交易技术`，应为 `营销&交易技术`）。

**常见噪声样式**：`未知作者`（解析失败）、`点这里关注→`（把页面 CTA 文案当成了作者名）、含未解码 HTML 实体（`营销&amp;交易技术`）。

**已确认的重复脏值（见到就直接改，不用再查页面）**：
- 作者位出现 **`发现明日产品的`** —— 某类公众号模板的 CTA 残句，同账号的多篇文章会反复出现（`硅星人Pro`、`APPSO` 都出现过），按表格 `source` 覆盖作者行即可；
- 同族变体 **`发布明日产品的`** 同样处理（APPSO 出现过），别当成新 bug；
- `source` 抓成 **`微信公众平台`** —— 抓取端没拿到账号名时的兜底脏值，改用本文的公众号名回填（作者位常已抓对，如「腾讯程序员」）。

这两类在回执里各点一句「已按 source / 公众号名订正」即可，**不要当成新 bug 反复解释**，也不必提议改抓取器。

**处理（2026-10-27 起脚本已内置清洗）**：`normalize_author()` 会解码 HTML 实体、去掉「作者：/文/By」前缀、命中引导词（关注 / 点击 / 扫码 / 在看 / 公众号…）或长度异常就**回退成公众号名**，兜底值本身脏（如页面只给「微信公众平台」）则写「未知作者」——所以正常情况下不会再产出脏值。**个人署名与公众号名不同是正常的**（如公众号「阿里技术」的文章署名「飞樰」）——`source` 记公众号名、`author` 记个人，**不要把 author 改成 source**；**同一公司的多个官方账号也算正常**（如 source 落「腾讯技术工程」、署名为「腾讯程序员」），照 source 原值保留，回执里点一句即可，不要改。只有命中引导词/HTML 实体/「未知作者」这类脏值才回退。**仍是脏值 = 回退没生效**，直接手改本地 md 的 `**作者**` 行（表格 `source` 通常抓对了，直接照它改），飞书 / IMA 照常推送，在交付汇报里点一句「作者行已修正」即可；**不要再提议改抓取器**（已修，重复提议等于刷屏）。同类还包括 **`source` 为空**（抓取侧没拿到公众号名，md 的「来源」只剩 URL）——用作者名或公众号名兜底，`+record-batch-update` 覆盖该字段并回读确认。

> ⚠️ **校验 md 改动要看头部行，别对全文做子串断言**：`"点这里关注" in text` 这类检查会**假阴性**——同一句 CTA 在正文末尾也常出现，作者行明明改好了却报「未修改」。用 `read_file` 看前 5 行确认，或只匹配 `**作者**: ` 那一行。

**公众号名怎么查回来**：先直接 `curl -sL -A '<桌面 Chrome UA>' "<mp url>"` 落盘，再 `grep -oE 'var nickname = htmlDecode\("[^"]+"\)'`——无登录态页面也会在脚本变量里带账号名（如 `var nickname = htmlDecode("阿里技术")`），一次请求即可回填，比搜索快。拿不到再去 `web_search` **标题原文**——腾讯新闻等的转载页（`news.qq.com/rain/a/…`）上写着账号名和发布时间，用它回填本地 md 的 `**作者**` 行与表格 `source`，再回读确认。

### 纯图文章：正文只有图片，摘要必然空转

有一类公众号文章（清单、教程、合集）整篇是图片：抓取成功、标题作者正常，但文字层只剩「版权声明 / 扫码关注 / 点赞在看」这类模板话，摘要只能写出「汇总了 N 个方法」。**不要把这种空摘要当成品交付。**

**诊断**：把 md 的 `## 正文` 去掉图片链接后不足 ~300 字，且图片数 ≥ 10。

**处理（本地 OCR，不走 API 也不耗配额）**：
1. 抽图片 URL 并带 Referer 下载（不带会被 mmbiz 拒）：`curl -sL -A "Mozilla/5.0" -e https://mp.weixin.qq.com/ -o img01.png "<url>"`
2. 识别：`swift {ocr-and-documents 技能目录}/scripts/macos_vision_ocr.swift img*.png`（macOS Vision，`zh-Hans`）
3. 用 OCR 结果重写摘要：清单文保留编号、关键数字、产品名；按数字重排，不要照抄 Vision 的版式顺序
4. **回填两处**：本地 md 的 `## 摘要` 段 + 飞书该条 `description`（`+record-batch-update` 覆盖，**别新建记录**），回读确认
5. 汇报写明「原摘要空转，已用图片 OCR 补全」

**排除广告**：文末招生 / 课程 / 活动海报（时间、地点、价格）不算正文，摘要里标注「文末为招生广告，可忽略」，别混进要点。

### 微信文章反爬（requests 抓取失败）

部分微信公众号文章会被反爬保护拦截，`requests+BeautifulSoup` 抓取后返回"未知标题"/"未知作者"，正文为页面底部交互元素（点赞、在看等）。

**诊断信号**：`collect_v2.py` 输出 `✅ 抓取成功: 未知标题`，GLM 摘要判断"无实质性文章内容"。

**修复流程**（浏览器辅助抓取）：
1. 用 `browser_navigate` 打开文章 URL
2. 用 `browser_snapshot(full=True)` 获取完整页面快照
3. 从快照中提取标题（`heading` 元素）、作者、正文（`StaticText` 节点拼接）
4. 手动构建 Markdown（含 frontmatter），保存到 `~/work/github/media-conent/raw/`
5. 用 `requests` 分别推送飞书 webhook、NotebookLM（`notebooklm source add`）、IMA（`/openapi/wiki/v1/import_urls`）

**注意**：这种情况较少见（约 5-10% 的公众号文章），大部分文章 requests 可正常抓取。无需为此改动 `collect_v2.py` 的默认抓取逻辑。

### X/Twitter 抓取

`collect_v2.py` 使用 twitter CLI（`/Users/felix/.local/bin/twitter`）抓取 X 内容，支持普通推文和 X Article 长文。

**支持的 URL 格式**：
- `https://x.com/<user>/status/<id>` — 普通推文
- `https://x.com/i/article/<id>` — X Article 长文链接

**Article 长文**：twitter CLI 返回的 JSON 中包含 `articleTitle` 和 `articleText` 字段，脚本自动检测并使用完整长文内容（可达 10000+ 字符）作为正文，标题使用 `articleTitle`。

**普通推文**：使用 `text` 字段作为正文，标题格式为 `@<screenName> 的推文`。

**附加信息**：正文末尾自动追加互动数据（❤️ likes / 🔁 retweets / 👁 views / 🔖 bookmarks）。

**作者格式**：`Name (@screenName)`。

**时间解析**：优先使用 `createdAtISO`（ISO 格式自动转本地时区），回退到 `createdAt`（Unix 时间戳）。

**已知限制**：
- twitter CLI 偶尔超时（已设 60s 超时），重跑即可
- 推文不存在或不可访问时返回明确错误
- twitter CLI 不稳定（用户要求不替换为 opencli），如超时可重试

**twitter CLI 数据结构**（供手动调试）：
```bash
/Users/felix/.local/bin/twitter tweet <URL> --json
```
关键字段：`author.screenName`、`author.name`、`text`、`createdAtISO`、`articleTitle`（可选）、`articleText`（可选）、`metrics.likes/retweets/views/bookmarks`。返回 `{"ok": true, "data": [tweet, ...]}`，第一条为主推文。
IMA OpenAPI 使用**非标准 header 名**（不是 `X-Client-Id` / `X-Api-Key`，否则返回 `code:200002`）：

```bash
curl -s -X POST "https://ima.qq.com/openapi/wiki/v1/import_urls" \
  -H "Content-Type: application/json" \
  -H "ima-openapi-clientid: $(cat ~/.config/ima/client_id)" \
  -H "ima-openapi-apikey: $(cat ~/.config/ima/api_key)" \
  -d '{"knowledge_base_id":"ima_kb_e7ouOFmL","urls":[]}'
```
返回 `code:51`（URL 列表不能为空）= 认证正常。返回 `code:200002` = header 名错误**或凭证过期**（`msg: "skill auth failed"`）。

### IMA `code:200002` 的两种原因

| 原因 | msg 字段 | 修复 |
|------|---------|------|
| header 名错误 | `skill auth failed` | 确认使用 `ima-openapi-clientid` / `ima-openapi-apikey` |
| 凭证过期/撤销 | `skill auth failed` | 登录 IMA 平台重新获取，更新 `~/.config/ima/client_id` 和 `api_key` |

> ⚠️ **脚本误报**：`collect_v2.py` 将 IMA 的 `code:200002` 错误捕获为 `HTTP Error 401: Unauthorized`（requests 异常处理），实际并非 HTTP 401，而是 IMA 业务层认证失败。看到脚本输出 `IMA 知识库添加失败: HTTP Error 401` 时，不要误判为 HTTP 层问题，应直接用 curl 诊断真实错误码。

### IMA 批量补传

当多篇文章 IMA 导入失败后，可用一条 curl 批量补传（IMA API 支持数组）：

```bash
curl -s -X POST "https://ima.qq.com/openapi/wiki/v1/import_urls" \
  -H "Content-Type: application/json" \
  -H "ima-openapi-clientid: $(cat ~/.config/ima/client_id)" \
  -H "ima-openapi-apikey: $(cat ~/.config/ima/api_key)" \
  -d '{"knowledge_base_id":"ima_kb_e7ouOFmL","urls":["url1","url2",...]}'
```

返回每个 URL 的 `ret_code: 0` 表示成功。比逐条调用更高效。

### NotebookLM `--notebook` 名称匹配失败

`notebooklm source add --notebook "AI 资讯"` 或 `notebooklm source list --notebook "AI 资讯"` 可能返回 `No notebook found starting with 'AI 资讯'`，即使笔记本确实存在。

**解决**：使用完整 notebook ID 而非名称。ID 为 `b08626a7-cda5-4dd2-b0e7-536eafb48274`（当前 V3）。

```bash
# ❌ 不可靠 — 经常失败
notebooklm source list --notebook "AI 资讯"

# ✅ 可靠 — 始终使用完整 ID
notebooklm source list --notebook "b08626a7-cda5-4dd2-b0e7-536eafb48274"
```

**注意**：`notebooklm list` 输出的 ID 可能被终端截断（如 `87c6e099-77f1-4727-8d82`），使用截断 ID 会导致 `account-routing mismatch` RPC 错误。

### 微信公众号反爬导致抓取失败（"未知标题"）

部分微信公众号文章使用反爬机制，requests+BeautifulSoup 抓取时返回"未知标题"/"未知作者"，GLM 摘要判断为"无实质性文章内容"。此时需要浏览器辅助抓取：

**诊断**：脚本输出 `✅ 抓取成功: 未知标题` 或 GLM 摘要说"只是社交平台界面交互提示语"。

**修复流程**：
1. 用 `browser_navigate` 打开 URL，获取完整页面快照
2. 从快照中提取标题、作者、正文内容
3. 手动构建 Markdown 文件（含 frontmatter），保存到 `~/work/github/media-conent/raw/`
4. 用 3 个并行的 `terminal()` 完成分发（NotebookLM 上传 + IMA 导入 + lark-cli 多维表格推送，语法同上方"微信文章反爬"节）

> ⚠️ 飞书推送必须用 `--as user`（bot 缺少 `base:record:create` scope）。中文文件名 NotebookLM 上传建议先 cp 为 ASCII 名称。

**注意**：这种情况较少见（约 5-10% 的公众号文章），大部分文章 requests 可正常抓取。无需为此改动 `collect_v2.py` 的默认抓取逻辑。

### YouTube 视频摘要为空导致飞书重复记录

YouTube 视频页面正文有限，`collect_v2.py` 抓取后 GLM 可能生成 0 字摘要。脚本仍会将空摘要记录推送到飞书多维表格。如果后续用 `lark-cli base +record-batch-create` 手动补推带摘要的记录，会产生**两条重复记录**。

**诊断**：脚本输出 `"summary": ""` 且飞书表格中出现同标题两条记录，一条 description 为空。

**修复**：用 `lark-cli base +record-search --keyword "关键词" --search-field title --as user` 找到两条记录，删除空摘要的那条（`lark-cli base +record-delete --record-id <id> --yes --as user`）。保留有摘要的版本。

**预防**：遇到 YouTube URL 且摘要为空时，不要用 `lark-cli base +record-batch-create` 补推，而是先搜索是否已有记录，有就改那条的 description —— 用 `lark-cli base +record-batch-update ... --json '{"update_records":{"<recID>":{"description":"新摘要"}}}'`（**没有 `+record-update` 这个子命令**，写了会报未知子命令）。

### 摘要过薄（非空但没抓住重点）

长文 / 工程长文被缩成一句话（实测约 60 字）、关键做法与数字全丢——**不是抓取失败**（正文完整、作者正常），是摘要 LLM 这一轮偷懒。

**诊断**：**字数不是唯一判据**——最典型的过薄长这样：100 字上下、句子结构是「某团队开源/发布了 X，**旨在解决** A、B、C 等挑战」，全在复述背景，**说不出它是怎么做的、有什么结果**。字数明显少于同批次其它文章，或读一遍答不出「是什么 / 怎么做 / 效果如何」三者中任意两项，即为过薄。

**清单/合集/教程类另有专属判据**：摘要里只有「介绍了 N 个 / 涵盖四大方向 / 包括 xx 等」而**没有点到任何一个具体条目名、产品名、关键数字或操作步骤**，即使字数过百也算过薄——读者拿它无法判断要不要点开。这类必须重写到「条目名 + 各自干什么」的粒度（长清单可四类各一句、条目用顿号排），并保留文中最硬的数字（版本、数量、耗时、比例），**连着作者给的口径一起写**——样本范围、「单次示例」、「该数字是流程状态不是缺陷」这类限定不能丢；裸数字进了表就会被当成承诺，而带口径的数字反而最能体现稿子的可信度。

**多点结构同理**：访谈、圆桌、年终复盘、榜单这类「10 个观点 / 5 个判断 / N 个瞬间」的稿子，摘要只写「围绕 X 强调 Y」也算过薄。每个点的标题或关键词都要落到摘要里，用 ①②③ 或分号串起；否则读者无法判断哪个点与自己相关。**但别把 N 个点平铺进摘要**：这类稿子挑 3~4 条最有信息量的主线（带硬数字的优先），其余并成一句定性结论——逐条铺十几点必然写到 550+ 再被字数门逼回来重压。

**反向要求：不许替作者补效果**。设计稿、方案稿、架构稿本来就没有量化结果，这时摘要要**明写「文中未给量化指标」或「当前实现与完整设计之间还有边界」**，不能把「设计了 X」写成「X 有效」，也不要拿别篇的数字顶上。有数字就按原文的数字与口径写（单次示例、样本范围、统计口径一并保留）；没数字就如实说没数字——这比编一个更可信，也是用户判断要不要点开的依据。

**技术规格照抄，不做同义改写**：编码/BOM、协议名、版本号、许可证、平台数量这类限定词，整句照抄原文，不要为了行文顺畅换说法。改写会让含义反转，而 `check_summary_facts.py` 只核数字，改错的语义它不会报（它跑绿不等于摘要对）。写「UTF-8 BOM」就不能写成「无 BOM 乱码」，写「20 个平台」就别说「覆盖所有主流平台」。

**摘要开头先用一句括号话点明体裁与利益关系**：厂商自述、作者自荐、出版方/机构书单推介（常带送书抽奖）、访谈整理稿、演讲实录、作者自测数据，都先说清再看内容——「（厂商自述，数据全是自家客户案例）」「（出版方推介，带送书福利）」「（访谈整理稿，公司自述口径）」「（推介口径，成本数字为作者自测）」。**播客 / 视频访谈的二次整理稿**写「（播客总结稿，翻译整理，非逐字稿）」；**官方号的成绩公告**（榜单名次、自测指标）写「（厂商官方公告，数据为团队自测）」，并带上原文的对照条件（「同一答题模型、同框架、只换 X」这类），不要写成第三方评测结论。这一句是读者判断可信度的唯一入口，缺了它，后面的数字会被当成第三方结论；回执里也要用一句话重复这个属性。

**作者自荐 / 工具推广稿要中性化并标注缺项**：文章主题就是作者自己做的工具时（「最近做了一个 X」+ 分场景罗列能力），脚本摘要会把营销句原样搬进来（「旨在解决…帮助用户把零散收藏转化为可复用的资料」），读起来像广告。规则：只写**可核实的能力与形态**（支持哪些平台/格式、导出到哪、是否需注册），删掉形容词与「帮助用户…」式收益句，并在摘要末尾加一句缺项说明——价格、完整平台清单、实测数据、限制条件里没给的，就写「作者自荐性质，未给价格与实测数据」。回执里也要点一句这是作者自荐，别让读者以为是第三方评测。**厂商官方号的产品介绍稿同样按这条处理**：通篇讲自家产品能力、没有第三方视角时，删掉形容词与收益句，只留可核实的能力与形态，末尾标「属厂商自述，未给误报率、独立测评与价格」，回执里点一句「原文是软文」。

**文末标了「内容由 AI 生成」的稿子要标注来源属性**：公众号常在页面末尾放一行「作者提示: 内容由 AI 生成」，抓进 `## 正文` 后只是不起眼的一行。摘要开头写一句「（注明内容由 AI 生成）」，回执里也带一句——它和作者自荐一样属于可信度前提，不能当独立作者的调研照搬结论。

**补写后的长度落在 470~560 字（目标 500，硬上限 600）**：脚本初稿常在 140~230 字（这正是过薄的量级），补写要装下关键数字、结构名（四层 / 五步 / 三类这种骨架）与口径、缺项说明。信息密集的工程长文（分节多、数字多）写到 500 上下是正常的；**超过 600 字才必须压**——实测 520~600 字照样正常入库、用户不回退，不必为了凑 500 反复删词（每多压一轮就多一轮 patch + 回填 + 回读）。——表格 `description` 读起来像正文，回执的 15 行预算也会被挤爆。

**首稿就按 470 字写，不要先写 550 再反复压**：典型浪费是「初稿 560 → 删两个短语 530 → 再删 510 → 再删 497」，每轮都要重跑 `len` + patch + 回填 + 回读，一篇文章多花三四轮往返。连着处理十几篇时这个浪费会累积成整段会话——写到 505 就该一次收尾，别再追问「还能不能再删 5 字」。

**数字超过 8 个时先取舍再动笔**：分节多、每段带两三个数字的工程长文（评测集规模、消融实验、发布参数、成本实测）最容易一写就冲到 530~600——保留「规模 / 效果 / 成本」三类结论数字，砍掉中间参数（采样次数、阈值、表数量、帧数、权限项数这类过程值），只留一组最有说服力的对比。数字堆得越全，结论越模糊，回执也越压不进 15 行。**别在同一篇上连做两轮「删词式」压缩**：一次只省 10~20 字，说明起点就超了；直接按上一条的四步顺序整句删。首稿预算这样分配：一句说清「是什么 + 谁做的」（60~80 字）、3~5 个硬数字撑住主体（250~300 字）、一句结论或口径（60~80 字）。动笔时主动舍弃三类内容——同类方案的评语、「他认为/他强调这很重要」这种态度句、可从上下文推出的中间步骤。**定稿带宽 470~560**；真压不下去时整句删，而不是逐词替换（逐词一轮只省 10~20 字，永远追不上 550 的起点）。

**写完立刻在代码里量长度，别靠目测**：`print(len(summary))`，>450 就按固定顺序压——① 删对同类方案的评语和「作者认为…」这类判断句；② 同类枚举并成一组，只留最硬的 5~8 个数字；③ 删「这也是 / 这一步 / 其实 / 也就是说」这类连接词；④ 仍超就砍最后一层的细节，保住前两层骨架。压到 380 以内再回填表格，**不要先写 450+ 字进表再回头改**（一篇文章改三遍，每次都得多回读一次）。

**用 `str.replace` 改摘要时，替换前后 `len()` 相同就说明没命中**：锚点少一个句号、多一个半角空格都会静默 no-op（写完回读还是旧摘要，字数一字不差）。发现 `len` 没变先打印锚点确认存在，再改；别以为是长度控制起了作用。

**顺序上先定稿再落盘**：在 `execute_code` 里把摘要写成字符串 → `print(len(...))` 调到 450 以内 → 再一次性 `patch` 本地 md、并从 md 里 regex 取出写 `updNNN.json`。先 patch 进 md 再量长度，超了就得回头再 patch，每篇白白多一轮读写。

**原文数字缺单位或量纲可疑时，照抄并标注，不替它换算**：留存率写成 `965`、及格线 `421` 这类没有百分号、看不出单位的值，摘要里写「965、及格线 421（原文如此，未标单位）」，不要自行补 `%` 或换算成倍数——换算出来的数看着严谨，实际是替作者编的；回执里一句带过，不展开猜测。

**处理**：
0. **先取证再动笔**：本地 md 上先 `grep -nE '[0-9]+(\.[0-9]+)?\s*(%|倍|条|个|人|天|周|月|美元)'` 和 `grep -nE '^#{2,4} '` 各扫一遍，把榜单分数、比例、候选数、耗时捞出来再写——凭印象重写必漏掉支撑结论的数字（实测漏过 2.95%、40.5%、1800 条候选、0.4 分差这类关键值）。`grep '^#{2,4} '` 为空不代表没内容（微信稿常整篇只有一个 `## 正文`），改扫段落首句。
1. 重跑一次 `/opt/homebrew/bin/python3 scripts/collect_v2.py <URL>`（脚本自带降级链，可能换到另一个引擎就好了）
   - **改摘要前先定位文件：直接用结果 JSON 的 `raw_markdown_path`**。按标题自己拼文件名经常找不到——保存时标题里的个别词会被改写（「不用」↔「不会」）、标点也换成全角；路径丢了就 `ls raw/ | grep '<日期前缀>_'` 取命中项，别拿名字最像的猜（会改错篇）。
2. 仍薄就读本地 md 的 `## 正文` 重写摘要，**两处一起改**（只改表格会让 md 与表长期不一致，下次检索对不上）：本地 md 用 `patch` 替换 `## 摘要` 与下一条 `---` 之间的整段，批量重写时用这个定位（`count=1` 只动摘要段，不碰正文里的 `---`）：

   ```python
   s = re.sub(r'## 摘要\n\n.*?\n\n---', '## 摘要\n\n' + new_summary + '\n\n---', s, count=1, flags=re.S)
   ```

> ⚠️ **用 `execute_code` 写中文摘要时，摘要正文里的半角双引号会截断 Python 字符串**：报 `SyntaxError: invalid character …`，行号常指向顿号或全角标点，看着像编码问题、其实是字符串提前闭合。整段用单引号包住、内部引号一律换成「」，或用三引号；不要反复改标点试错。
>
> ⚠️ **微信抓取经常丢章节标题**：md 里只剩 `## 01`…`## 07`，甚至整篇只有一个 `## 正文`。**不要靠 headings 判断文章结构**，直接扫正文段落抓「机制名 + 硬数字」；补写后的摘要必须能回答「怎么做的、效果多少」，不能停在「比较了三种方式」这种无信息句。

3. 表格：先拿 recID —— `lark-cli base +record-search --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" --table-id "tblXp6DHjQPomXbv" --keyword "<标题片段>" --search-field title --as user`（没有 `--query` 这个 flag，写了会报 unknown flag）——再覆盖那条记录（不要新建，会变成同标题两条）。**更省事的一条命令：`lark-cli base +record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 1 > r.txt 2>&1`，然后 `grep -oE 'rec[A-Za-z0-9]{8,}' r.txt | head -1` 取 recID**——同一份输出里就带着标题，先核对标题与本文一致再写；比解析 `--format json` 省事（它的 `data.data` 是二维数组、且长输出会被工具截断成半个 JSON）。**record-search 返回 count=0 不代表没入库**（索引延迟 + 分词匹配），改用 `+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5`，**逐条比对 title、确认就是你要改的那篇再取 recID**；不要因为 search 空就重跑脚本重复入库。

> ⚠️ **绝不能拿「最新一条」当「刚写的那条」**：`--limit 1` 只按 updatetime 排序，刚写入的记录排序可能滞后，取到的往往还是上一篇。用它去 `+record-batch-update` 会**把上一篇的 description 覆盖成本篇内容**（本会话真实发生过，事后要两条都修）。规则：**标题不匹配就不写**；批量更新时用 `update_records` 一次带多个 recID，写完逐条回读 title/description 核对。
>
> **安全取 recID 的写法**：`+record-list --sort-json '[{"field":"updatetime","desc":true}]' --limit 5 > r.txt`，再 `grep -n "<标题片段>" r.txt` 定位标题行，**从同一行取 recID**（markdown 表里 recID 与 title 在同一行）。不要用 `grep rec[A-Za-z0-9]* | head -1`——那是「最新」，不是「本篇」；标题行没命中就说明这条还没写进去，先回读确认，不要硬着头皮更新。
>
> **可照抄的取 recID 片段**（标题命中才取值，命中不到就打印 `NO_MATCH` 并停下）：
>
> ```bash
> cd ~/.hermes/cache/scratch && lark-cli base +record-list \
>   --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" --table-id "tblXp6DHjQPomXbv" --as user \
>   --sort-json '[{"field":"updatetime","desc":true}]' --limit 5 > r.txt 2>&1
> /opt/homebrew/bin/python3 - <<'PY'
> import re
> key = "<标题片段>"
> for line in open('/Users/felix/.hermes/cache/scratch/r.txt', encoding='utf-8'):
>     if key in line:
>         m = re.search(r'rec[A-Za-z0-9]{8,}', line)
>         if m: print(m.group(0)); break
> else: print('NO_MATCH')
> PY
> ```
>
> **一眼看清「recID + 标题」对照**：`+record-list` 默认输出 markdown 表，recID 与 title 在同一行，用 `grep -oE '^\| reczz[A-Za-z0-9]+ \| .{0,20}'` 一次列出最近几条的 id 前缀与标题，比 ndjson 省事，也不用碰会退化成二维数组的 `--format json`。多篇连着处理、或上一篇被中断后回头补做时，用它挑出本篇的 recID，而不是取最新一条。
>
> **批量入库时的固定收尾**：每篇都走「取 recID → 写 `updNNN.json`（`{"update_records":{rid:{"description":...}}}`）→ `+record-batch-update --json @./updNNN.json` → 回读该 recID 的 title + description」；需要同时改分类时把 `category` 与 `description` 放进同一条 `update_records[rid]` 一次发掉（`{'description': sm, 'category': '其他'}`），别分两轮 update——每多一轮就多一次 5 秒回读等待，分类修正还会多占一次写入。`ok: true` 不等于改对了记录，只等于命令执行了。**recID 只能从这条回读输出里取，不许按 `reczz…` 的格式拼一个、也不许沿用上一篇的 id**——拼出来的 id 写进 payload 要么命中不存在的记录、要么静默改到别人那条，而回读看起来「成功」（`ok: true`）。所以顺序是先在 `+record-list` 的输出里按标题认准本篇那条、拿到 recID，再写 `updNNN.json`；**别在还不知道 recID 时就把 payload 文件写好**（等于先猜后查）。回读用 `record_id / category / len(description)` 加一个只在本篇出现的词（产品名、架构名、独有术语）做断言即可，不必把整段摘要再打一遍——批量十篇时这一步省掉的 token 很可观。
>
> **写 `updNNN.json` 前从本地 md 里取摘要，不要照摘要再手抄一遍**：`re.search(r'## 摘要\n\n(.+?)\n\n---', md, re.S).group(1).strip()` 取出的就是刚 patch 进 md 的那段，直接序列化进 payload。手抄第二遍必然与 md 漂移（少一句限定、换个标点），下次按 md 检索就和表对不上。
>
> ⚠️ **取出来之后先断言它是新版再回填**：`re.sub(...)` 没命中（摘要正文里自己带了 `\n\n---`、或 pattern 里换行对不上）时不会报错，`re.search` 取出的还是脚本初稿——把初稿回填进表，摘要字数从 200 变 500 的成果当场丢掉（回读 len 才看得见）。回填前加一句 `assert len(s) > 380` 或断言含新写进去的专有名词（题名/产品名），不过就回头查 md 里的 `## 摘要` 段是不是真被换了。

> ⚠️ **从 record-search 输出里取 recID 用正则，不要按行号 `sed -n`**：输出前面会多出一行 `_record_id is metadata for record operations...` 的说明，表头行号随查询漂移，`sed -n '3p'` / `'5p'` 取到的是表头或分隔线。用 `re.search(r'rec[A-Za-z0-9]{8,}', stdout)` 一次拿到。

```bash
lark-cli base +record-batch-update --base-token "Tn1vbRQyraNFvAstbqicUlIJnue" \
  --table-id "tblXp6DHjQPomXbv" --as user \
  --json '{"update_records":{"<recID>":{"description":"补写的摘要"}}}'
```

3. 汇报时**点明「摘要偏薄」并给出补写版**，不要照抄脚本输出假装完整；补写的摘要不要再带 markdown 标题层级，表格字段是纯文本

### NotebookLM 上传失败（综合）

NotebookLM 上传有约 20-30% 的偶发失败率（空错误信息），脚本已内置自动重试（3次，递增等待 3s/6s）。即使重试后仍失败的文章，**不需要立即手动补传**——每日 21:00 例行维护 cron 任务（job_id: 60bbd91f0554）的「维护项 4：NotebookLM 补传失败文章」会自动检测并补传当日遗漏。

**原因1：Google 认证过期**（最常见）

症状：`notebooklm list` 或 `source add` 返回空 `Error:`，`-vv` 日志显示 CSRF token 获取失败。

诊断：`/opt/homebrew/bin/python3.14 -m notebooklm doctor` 确认 auth 状态。

修复：`/opt/homebrew/bin/python3.14 -m notebooklm login`（需浏览器交互）。

**原因2：中文文件名**

含括号等特殊字符可能导致 `Error:`。解决：先复制为 ASCII 文件名再上传。

```bash
cp "中文文件名.md" /tmp/english-name.md
/opt/homebrew/bin/python3.14 -m notebooklm source add /tmp/english-name.md --notebook "b08626a7-cda5-4dd2-b0e7-536eafb48274"
```

> **实测**：`notebooklm source add` 对大多数中文文件名（含 `+`、`：`、`？` 等）可直接上传成功，无需 ASCII 转换。只有在明确报错时才需要 ASCII workaround。建议先尝试直接上传。

**原因3：间歇性连接失败（CLI 返回空 `Error:`）**

`notebooklm source list`、`source add` 等操作偶发返回空 `Error:`，`-vv` 日志显示 `Fetching CSRF and session tokens` 后立即失败。`auth check --test` 仍通过。这是 Google 端的瞬态限流或会话冲突。

**处理**：等几秒重试即可。不要误判为认证过期去跑 `login`。连续 3+ 次失败再考虑 `login`。

**原因4：Google 账号路由冲突（`status code 5 (Not found)`）**

多 Google 账号登录时，CLI 请求可能路由到错误的账号，导致 RPC 返回 null + status 5。**`notebooklm doctor` 全部通过但操作仍失败**是此问题的特征。

**诊断**：`notebooklm -vv source list` 日志显示 RPC 响应中 result 为 null + status 5。`notebooklm list` 可能正常返回笔记本列表。

**处理**：
1. 浏览器中登出多余 Google 账号，只保留一个
2. 临时绕过：尝试另一个 CLI 入口（`/opt/homebrew/bin/notebooklm` vs `/opt/homebrew/bin/python3.14 -m notebooklm`）
3. 已知 issue：#114、#294

**原因5：笔记本 source 数量达到上限（`Failed to get SOURCE_ID from registration response`）**
**原因5：笔记本 source 数量达到上限（`Failed to get SOURCE_ID from registration response`）**
⚠️ **高复发率**：此问题已发生三次（V1@273, V2@300, 预计 V3 也终将满）。是 NotebookLM 的硬限制，非 bug。
当笔记本内 source 数量接近/超过上限（实测 273(V1)/300(V2) 个时触发），所有 `source add` 操作会稳定失败，返回 `Failed to get SOURCE_ID from registration response` 或 `RPC ADD_SOURCE failed`。`doctor` 检查全部通过，认证正常。

**诊断信号**：
- 所有上传稳定失败（不是偶发），重试无改善
- `doctor` 全绿，`source list` 正常返回
- 新建笔记本后上传立即成功 → 确认是 source 数量问题

**处理**：
1. 新建笔记本（`notebooklm create "AI 资讯 V<n>"`），记录新 UUID
2. 更新三处配置：
   - `collect_v2.py` 中的 `NOTEBOOK_ID` 和 `NOTEBOOK_NAME`
   - `news-collect` SKILL.md 中的 `NOTEBOOK_ID` 和迁移历史
   - `llm-wiki references/daily-maintenance-cron.md` 中的 notebook ID
3. 可选：清理旧笔记本中的垃圾 source（`notebooklm_upload_*`、`upload_*`、`tmp*`、`nb-upload-*` 等残留）
4. 验证：用新 ID 测试上传一篇，确认成功

### 每日维护：NotebookLM 补传与垃圾清理

> 详细操作模式见 [references/notebooklm-maintenance.md](references/notebooklm-maintenance.md)
>
> IMA 知识库健康检查与维护见 [references/ima-maintenance.md](references/ima-maintenance.md)

每日维护 cron (21:00) 除补传外，还应清理 `notebooklm_upload_*`、`upload_b2_*`、`upload_b3_*`、`nb_upload_missing.md` 等残留 source。

**比对本地文章 vs NotebookLM 已有 source：**

1. `notebooklm source list 2>&1` — 标题被截断（加 `…`），但可用于前缀匹配
2. `notebooklm metadata 2>&1` — 显示完整标题和 source 总数（如 `Sources (251)`），更可靠
3. 提取 `source list` 中的日期前缀标题（`2026-05-14_75K…`），与本地 `raw/*.md` 文件名做前缀匹配，找出缺失项

**清理垃圾 source：**

`delete-by-title` 是最可靠方式，但需注意：
- 如果标题匹配多个 source，CLI 会报错并给出完整 UUID — 从错误信息中提取 UUID 后用 `source delete <full-uuid>` 逐个删除
- `source list` 中的 ID 被截断（`9b93f4f…`），不能直接传给 `source delete` — 必须用 `delete-by-title` 或从 `delete-by-title` 的错误信息中获取完整 ID

```bash
# 清理 notebooklm_upload_* 残留
notebooklm source delete-by-title "notebooklm_upload_0.md" -y
# 如果报 "matches 2 sources" → 提取完整 ID
notebooklm source delete "<full-uuid-from-error>"
```

## 每日维护 Cron

每天 21:00 自动执行 **2 项维护（Git 提交 media-conent、IMA 认证检查）**。**Wiki 同步已取消**（本地 `~/wiki` 已按要求删除，维护任务里明写了「不要重建」），NotebookLM 补传已移除。详见 [references/daily-maintenance-cron.md](references/daily-maintenance-cron.md)。

## 文件结构

```
news-collect/
├── SKILL.md                    # 技能文档
├── references/
│   ├── ima-maintenance.md       # IMA 知识库每日维护操作手册
│   ├── notebooklm-maintenance.md # NotebookLM 每日维护操作手册
│   └── manual-ingest.md         # 抓取失败时复用 collect_v2 函数的手工入库流程
└── scripts/
    ├── collect_v2.py            # ⭐ V2 主脚本（增强版）
    ├── eval_classify.py          # 分类回放自检（表内分类 vs 新判定对照）
    ├── fix_raw_filenames.py     # 清理 raw/ 历史文件名的非法字符（默认预览，--apply 执行）
    ├── fetch_feishu_wiki.py     # 飞书 Wiki 抓取辅助
    └── fetch_content.py          # 旧版（保留兼容）
```

## 更新日志

> ⚠️ **维护本文件的规矩**：某条历史结论与**现场取证**冲突时（尤其是「不可能 / 别改 / 一定是 X」这类断言），**就地改掉那句话并注明旧结论作废**，不要在下面追加「UPDATE: 其实……」。留在原位的旧结论会继续误导下一次会话——本文件里「category 是飞书 AI 字段、别动分类器」就是这种留下的错话，害得后续会话把真判错误归因成飞书重算。

### v2.8 (2026-12-25)
- 🆕 新增第 5 步 `ingest_to_featured_news()`：飞书推送成功后向 `POST https://devmaster.cn/api/featured-news/ingest` 写一条（externalId = `news-collect:` + url sha1 前 16 位，按 externalId 幂等）；token 在 `.env` 的 `FEATURED_NEWS_INGEST_TOKEN`；失败不中断流程，`--no-push` 时跳过。步骤编号 4/5→5/6、6/6。
- ⚠️ 该接口写入 id 为 `api:<externalId>`，而 `GET /api/featured-news` 列表已在读飞书表（id=reczz…），只按 externalId 去重不按 url，会写重；接口无删除能力。

### v2.7 (2026-11-18)
- 🔧 **停用 NotebookLM**：移除 `--notebook` / `--no-notebook` / `--format` 三个参数、主流程上传步骤、结果 JSON 的 `notebooklm` 字段；步骤编号回到 1/5 → 5/5。`upload_to_notebooklm()` 保留但标注停用、不再被调用。本文件里 NotebookLM 章节一律视为历史资料。
- 🔧 脚本改动的冒烟测试统一用 `--no-push` + 已入库 URL，跑完删掉生成的 `_2.md` 副本。

### v2.6 (2026-10-27)
- 🔧 **分类改为「主模型优先、规则兜底」**：`classify_article()` 先调主模型（`news-collect/.env` 的 `OPENAI_*`，与摘要同源）按「文章主体是什么、想给读者什么」从 10 个固定选项里选一个；模型不可用、超时或输出识别不了（`_match_category` 对不齐选项）才降级到加权关键词规则。
- 🔧 **规则兜底同步改良**：标题命中权重 ×3（原来只看单条最高权重关键词，正文里顺带提一个词就能压过主题）、同分类内累加打分、低于阈值返回「无匹配类别」而不是硬塞 `AI软件工程`。
- 🆕 `scripts/eval_classify.py`：回放最近 N 篇，输出「表内分类 vs 新判定」对照 —— 改口径前后都跑它，用数据汇报，不要凭感觉说「准多了」。
- 🔧 **IMA 修复**：KB ID 换成 `ima_kb_e7ouOFmL`（旧 base64 串返回 `code:220004`）；业务码非 0 时打印 `❌ IMA 入库失败(...)` 并提示人工补导，不再出现假成功。

### v2.5 (2026-09-30)
- 🔧 **修复：摘要超长时句中残缺**。旧逻辑按字符硬切、且最后一个句号位置不足上限的 50~60% 时直接截断补句号，会产出「…能否稳定产。」这类残缺结尾（连续两天复现）。新增 `_truncate_to_sentence(text, max_length, tolerance=SUMMARY_TRUNCATION_TOLERANCE)`：在「上限 + 40 字」内取最后一个句末标点并**整句保留**——宁可超出几个字，也不从句子中间劈开；窗口内无句末标点时依次回退到「上限以内的句末标点」→「窗口内的分句标点（补句号）」→「硬切补句号」。三处截断点（LLM 摘要、思考泄漏提取、规则摘要）统一走该函数。
- 🔧 **修复：结尾标点拼接错误**。摘要以「！」「？」结尾时旧逻辑会拼成「！。」，现统一由 `_normalize_ending()` 归一化为句号。
- ⚠️ 摘要长度上界由 `max_length` 变为 `max_length + 40`（默认 240 字），摘要字段下游无硬长度限制。

### v2.4 (2026-08-23)
- 🔧 变更：摘要降级链第2优先从 hongmacc (gpt-5.4-mini) 改为 deepseek-v4-flash — 配置优先从 `news-collect/.env` 读取 `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL`（https://api.deepseek.com），回退到 Hermes 环境配置。触发条件不变（GLM 超时/报错/返回无效内容时降级）

### v2.3 (2026-08-06)
- 🔧 改进：GLM 思考泄漏兼容 — 新增 `_is_thinking_leak()` + `_extract_summary_from_thinking()`，当 GLM 输出分析过程时自动提取有效摘要（策略：标记提取→过滤分析行→兜底取最后段落），而非直接丢弃降级
- 🔧 改进：思考泄漏检测覆盖更广 — 支持 `步骤/方法/要点/结构/背景/核心/关键/主要/特点/目标/思路/方向` 等更多分析关键词，以及多行占比>50%的检测
- 🔧 改进：摘要 prompt 优化 — 简化指令结构，用"禁止输出"替代"不要输出"，降低 LLM 跑偏概率

### v2.2 (2026-05-29)
- 🔧 改进：规则摘要引擎噪声清洗 — 新增 `_clean_content_for_summary()` 函数，过滤作者/编辑行、纯名字行、阅读器交互文本、图片链接、emoji 行等噪声
- 🔧 改进：规则摘要支持行内清洗 — 长"元数据+正文"混合行只去除标记部分，不丢弃正文
- 🔧 改进：规则摘要参数优化 — intro 区域 500→800 字符，句子长度 20-150→15-200，补充更多句子到摘要

### v2.1 (2026-05-09)
- 🔧 改进：X/Twitter 抓取全面优化 — 使用完整路径 `/Users/felix/.local/bin/twitter`，支持 X Article 长文（`articleTitle`/`articleText`），修正字段名（`screenName`），使用 `createdAtISO` 时间解析，附加互动数据
- 🆕 新增：`is_twitter_url` 支持 `/i/article/` 长文链接匹配
- 🔧 改进：超时从 30s 增加到 60s，增加空列表保护和 JSON 解析错误捕获
- 🔧 改进：IMA 知识库移除公众号限制（公众号、飞书文档、通用 URL 均可导入），但排除 X/Twitter（IMA 无法解析其页面）

### v2.0 (2026-04-20)
- ✨ 新增：NotebookLM 深度集成
- ✨ 新增：支持生成报告、思维导图、PPT、播客、Quiz
- ✨ 新增：批量处理功能
- 🔧 改进：微信文章抓取稳定性
- 🔧 改进：智能输出控制（灵活选择推送目标）
- 🔧 改进：摘要生成逻辑优化

### v1.0
- 基础功能：抓取、摘要、推送
- 支持微信公众号、网页、飞书 Wiki
- IMA 知识库集成
