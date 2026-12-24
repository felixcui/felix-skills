---
name: ai-news-fetcher
description: 获取微信公众号 RSS 中的 AI 资讯并生成每日分类日报，可选保存 Markdown、写入 DevMaster、创建微信公众号草稿或发布。用户需要每日 AI 资讯汇总、新闻监控或发布日报时使用。
---

# AI 资讯获取器

根据用户需要选择获取、创建草稿或发布流程。分类、热点归纳、过滤和 Markdown 排版由脚本实现；不要在本文件重复维护类别清单或算法细节。

> **「每日早报」指哪个**：用户说「早报」「每日早报」且末了提到微信公众号/草稿/摘要时，指的是**本技能的 AI 资讯日报**（06:30 跑、发草稿箱），不是 07:00 那条发飞书的个人早报 cron。两条都叫早报，改之前先看他说的是不是「发布到公众号」。

## 常用操作

在技能目录下运行：

```bash
# 获取最近一天的资讯，输出 Markdown
/opt/homebrew/bin/python3 scripts/fetch_ai_news.py

# 仅用规则分类
/opt/homebrew/bin/python3 scripts/fetch_ai_news.py --method rule

# 创建微信公众号草稿
/opt/homebrew/bin/python3 scripts/publish_to_wechat.py --create-draft

# 创建并发布文章
/opt/homebrew/bin/python3 scripts/publish_to_wechat.py --publish

# 指定日期创建草稿
/opt/homebrew/bin/python3 scripts/publish_to_wechat.py --create-draft --date YYYY-MM-DD

# 创建草稿时跳过 DevMaster 入库
/opt/homebrew/bin/python3 scripts/publish_to_wechat.py --create-draft --no-db
```

`--days` 可指定查询天数。`--date` 仅由发布脚本支持。发布脚本负责串起获取、生成 Markdown、转换 HTML 和创建草稿，不要改为手工分步执行。`--publish` 会实际发布；预览时使用 `--create-draft`。

发布脚本将 Markdown 保存为 `ai-news-YYYY-MM-DD.md`：可用 `NEWS_OUTPUT_DIR` 指定目录，默认是技能目录下的 `output/`。单独运行获取脚本时，Markdown 输出到标准输出；若配置了 `DEVELMASTER_API_KEY`，该命令也会尝试写入 DevMaster。发布脚本可用 `--no-db` 跳过入库。

## 过滤公众号（EXCLUDED_BIZ_IDS）

用户给一个数字 ID 要求「过滤这个号」时，改 `scripts/fetch_ai_news.py` 顶部的 `EXCLUDED_BIZ_IDS`：

1. **按数值顺序插到对应位置**——集合是人工排序的，乱插下次没法核对哪几个是新加的。
2. `biz_id` 是 RSS 源里的**数字字符串**（如 `3276214871` = 「长庆油田」），不是公众号 fakeid / base64；脚本取数与渲染两处都用 `str(item.get("biz_id",""))` 比较，直接塞字符串即可。
3. 用真实 feed 验两件事：这个 ID 确实是那个号，且加完真的被剔除。注意 **`.env` 的 `AI_NEWS_API_BASE` 会覆盖脚本默认域**，别拿默认域名去试：

```bash
cd ~/.hermes/skills/felix-skills/skills/ai-news-fetcher
K=$(grep '^AI_NEWS_API_KEY=' .env | cut -d= -f2)
B=$(grep '^AI_NEWS_API_BASE=' .env | cut -d= -f2)
curl -s "$B/api/query?k=$K&content=0&before=$(date +%Y%m%d)&after=$(date -v-3d +%Y%m%d)" -o /tmp/feed.json
/opt/homebrew/bin/python3 - <<'PY'
import importlib.util, json
spec = importlib.util.spec_from_file_location("fan", "scripts/fetch_ai_news.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
items = json.load(open('/tmp/feed.json'))['data']
new = "3276214871"   # 换成刚加的那条
hit = [i for i in items if str(i.get('biz_id','')) == new]
kept = [i for i in items if str(i.get('biz_id','')) not in m.EXCLUDED_BIZ_IDS]
print("集合大小", len(m.EXCLUDED_BIZ_IDS), "| ID 在集合中", new in m.EXCLUDED_BIZ_IDS)
print(f"过滤前 {len(items)} 条 → 过滤后 {len(kept)} 条")
print("剩余中该号条数", sum(1 for i in kept if str(i.get('biz_id','')) == new), "| 该号是", {i.get('biz_name') for i in hit})
PY
```

4. 改动**无需重启或重跑**，下一次 06:30 日报自动生效；汇报时给出「X 条 → Y 条」与命中的公众号名，证明改动真实生效。

## 汇总一段时间的热点（周报 / 月报）

用户要「基于早报和收藏的内容，总结上周 / 最近 N 天的热点」时，从早报存档 + 收藏库取数再汇总；取数正则、组织顺序与坑点见 [references/weekly-rollup.md](references/weekly-rollup.md)。

另有一条**定时周报**（每周六 18:00、窗口上周日→本周六、每条 **60–100 字**、≤20 条、投递**当前会话**（`deliver: origin`）而不是群）。定时版与临时汇总的窗口和体量不同，参数表、交付前的事实核对与迁移规则同见该 reference，改 cron 时不要动它的 prompt 口径之外的东西。

## 日报质量体检（用户问「有什么优化空间」时）

先跑审计再提建议：统计口径、可复制脚本、近两周实测基线（条数波动 / 单类占比 / 热点条数 / 跨天重复 / 来源集中度）与尚未实施的改进项见 [references/daily-report-audit.md](references/daily-report-audit.md)。记住两条硬口径：**日报只做分类排序不精选**，减量建议要先点明与该口径冲突；**不要提硬上限砍条数**。

## 日报内容口径（用户明确要求，改前先确认）

- **今日热点每条一句话**：直接讲事实——发生了什么、谁做了什么、有什么关键数字或影响。不要「主题：说明」两截式，不要用冒号把一句话切成前后两半；热点 JSON 只出 `topic` 一个字段，不出 `summary`。
- **禁止元叙述**：不写「多篇文章报道」「多篇文章围绕」「集中报道」「篇文章」「标题」「篇数」这类描述报道行为的措辞——读者只关心事情本身，不关心有几篇报道。
- **热点条目不设加粗**：正文里的 `<strong>` 是全文唯一的加粗正文，观感与其它章节（普通字重）不一致；热点条目与分类条目保持同一字重。
- **`###` 小标题保持加粗**：调整正文样式时不要连带改标题。
- **公众号与飞书同一口径**：两端共用同一份 markdown，不要按平台分叉（`format_news_markdown` 的 `platform` 参数是历史遗留，函数里并未使用）。
- **排除活动/招募类主题**：活动、会议、沙龙、嘉年华、报名、征集、招聘、课程招生、比赛报名及其回顾稿/宣传稿，不参与热点归纳（正文里这类标题本就被过滤，热点再捞回来等于绕过过滤器）。这条要写成提示词的**第 1 条**「先剔除再归纳」，并明写「即使条数最多、占比最高也不能成为热点」——放末尾当补充规则会被同一批要求里的「按涉及文章数排序」压过（实测注入 4 条同类标题时模型照样把它排成热点）。
- 上述任一条要改，必须同时改三处：`summarize_hot_topics_with_ai` 的提示词、`valid_topics` 的字段校验、`format_news_markdown` 的条目拼装。只改一处会出现「模型输出两句、排版只拼一句」的错位。
- 改完要实跑验证：热点提示词改动直接跑 `/opt/homebrew/bin/python3 scripts/verify_hot_topics.py`（真实 feed 跑一遍 + 注入 4 条活动/招募标题再跑一遍，断言热点不含活动词、不含报道腔、每条一句话；退出码 1 = 有失败项）；排版改动渲染后数 `<strong>`。改完按 [references/wechat-draft-refresh.md](references/wechat-draft-refresh.md) 原地刷新当天草稿。

## 标题与摘要（digest）口径

标题是日报唯一的转化杠杆，也是历史最弱的一环：脚本默认标题是 `AI 资讯日报-YYYY.MM.DD`（栏目名 + 日期），在订阅号列表里天天一个样，既不体现当天信息，也不给点开的理由。用户明确说过「标题不太好」。改标题属**行为变更**，方案先给用户选，选定后再动 `publish_to_wechat.py`。

- **日报的性质是「多号汇总」，不是快讯**：卖点是有多少篇、多少个号在写、大家集中在写哪两件事，不要包装成独家或首发。
- **推荐形态**：`AI 资讯日报｜{N} 篇：{主题A}、{主题B}`。N 用真实统计（条数 + 去重后的公众号数），主题取当日热点前两条并压到 8 字以内。
- **标题硬约束**：总长 ≤ 24 字（手机列表不截断）；必须含一个具体名词 + 动词（模型名/公司名 + 发生了什么）；不用「重磅 / 炸裂 / 刚刚」；「AI 资讯日报」放最前当栏目，不放在末尾当后缀。
- **粉丝层的克制**：这个号挂在体制内单位名下，媒体式悬念标题（「……第一天，对手开始发钱」）一个月最多用一两次，默认用信息密度型。
- **计数前必须先跨源去重**：同一事件常被多个号写成近乎相同的标题（同名文章会同时进表），不去重会让「N 篇」注水、阅读体验变差。按 `title` 归一化（去空白与标点）比对同日条目，重复的只留一篇并在正文里合并来源。
- **验证草稿参数改动不要真建草稿**：改标题/摘要（digest）后，用 `WeChatNewsPublisher.__new__()` 造实例、把 `_get_wechat_client` 换成只记录 `kwargs` 的假客户端，再调 `create_draft(html, date=..., digest=...)`，直接检查传给 `draft/add` 的 `title` / `digest`。真跑一次会在草稿箱留下同标题副本，还得手工删。
- **digest（摘要）已改为取当日「今日热点」**：`_extract_hot_digest()` 从日报 Markdown 的 `### 🔥 今日热点` 小节抓条目，去链接/反引号/加粗后空格连成一段，**按公众号 120 字上限**截断（优先在句号、叹号、问号、分号处收尾，否则加省略号）。没有热点小节时回退到旧的通用文案。不要在 `create_draft` 里改回固定文案。

## 配置

按需在技能根目录 `.env` 中配置。获取资讯需要 RSS；AI 分类/热点、入库和公众号发布可分别配置：

```bash
AI_NEWS_API_KEY=...
AI_NEWS_API_BASE=http://59.110.150.199:8081/

OPENAI_API_KEY=...
OPENAI_BASE_URL=...
OPENAI_MODEL=...
DEEPSEEK_API_KEY=...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash

DEVELMASTER_API_KEY=...

WECHAT_APPID=...
WECHAT_APPSECRET=...
BAOYU_MARKDOWN_TO_HTML_DIR=~/work/skills/baoyu-skills/skills/baoyu-markdown-to-html
NEWS_OUTPUT_DIR=...
```

若主模型未配置或不可用，分类会尝试备用模型，再回退到脚本内置规则；热点总结只使用已配置的 AI 服务，失败时省略热点，不使用关键词兜底。RSS 地址末尾的斜杠由脚本处理。DeepSeek 密钥也可从 `~/.hermes/.env` 读取。

> **资讯源迁移（2026-11-04）**：抓取服务从 `http://8.130.209.77:8081` 迁到 **`http://59.110.150.199:8081`**。旧 IP 现在直接返回空响应（`curl: (52) Empty reply from server`），脚本会表现为「0 条资讯 / 日报为空」。**排查顺序**：先 `curl -sS -m 10 -o /dev/null -w '%{http_code}' http://59.110.150.199:8081/` 确认服务在，再 `python3 -c "import fetch_ai_news as f; print(len(f.get_raw_news(1)))"` 看抓取条数；`.env` 与脚本内置默认值都指向新地址，换 IP 时两处都要改。

## 取数窗口与采集状态（排查「今天怎么没数据」）

- **`after` / `before` 都是开区间**：`/api/query` 只返回 `after < created < before` 的条目。脚本 `--days 1` 传的是「昨天 → 今天」，所以**只覆盖昨天一整天，今天的文章一条都不含**——早上拿 `--days 1` 探今天，看到的 0 条是窗口问题，不是采集停了。要看今天的量用 `--days 2`，手工探针把 `before` 往后推一天：

```bash
B=${AI_NEWS_API_BASE%/}
curl -s "$B/api/query?k=$AI_NEWS_API_KEY&content=0&before=$(date -v+1d +%Y%m%d)&after=$(date -v-1d +%Y%m%d)" -o /tmp/feed.json
```

- **分清「接口坏」和「采集停」**：HTTP 200 + `err` 为空 + `data` 是数组 = 接口正常（只有缺 `k` 才回 `k param is empty`）。返回 200 但**最新 `created` 停住、当天 0 条、前一天从平常的 150~180 条骤降** = 采集端停更：服务是 Wechat2RSS，公众号登录态过期，需在服务端重新扫码登录，恢复后会把断档的几小时补回来（等几分钟再查，别急着改脚本或换源）。
- 该服务只有根页面和 `/api/query`，`/health`、`/api/status` 全是 404——**别用它们判健康**，404 不代表服务挂了。
- 停更当天**不要留空草稿**：日报会产出「暂无AI相关资讯」但脚本照样建草稿，确认当天 0 条就先把草稿删掉，修好采集端再补跑。

## 发布依赖与故障处理

- 微信发布需要 `baoyu-markdown-to-html` 和 `aicoding-news-weekly/scripts/wechat_api_client.py`。凭证、密钥等敏感信息只放在 `.env`，不要写入文档或提交到版本库。
- 微信封面素材 ID 可能过期。若草稿接口报 `40007 invalid media_id`，重新上传封面后更新发布脚本默认素材 ID，或用 `--cover-image` / `--thumb-media-id` 指定封面。
- 若微信报 `45166 invalid content hint`，检查资讯标题中的半角 `]` 是否破坏 Markdown 链接，修正后再创建草稿。
- **模型报 400 / 429 时先探端点，不要改脚本里的模型名**：`.env` 的 `OPENAI_*` 才是分类与热点实际使用的模型（与 Hermes 运行时模型解耦，Hermes 切了模型这里不会自动跟着变）。看到 `HTTP 400 … supported API model names are …` 或 `429 … quota has been exhausted`，用一条最小 `/chat/completions` 请求分别打 `OPENAI_BASE_URL` 和 `DEEPSEEK_BASE_URL`，把 `OPENAI_*` 指到真正回话的端点（模型名与 Hermes 主模型一致；DeepSeek 官方端点接受 `enable_thinking:false`），探针通过后再跑发布脚本。
- **补跑当天日报前先查两处，别直接重跑**：① `sqlite3 ~/.hermes/cron/executions.db "select scheduled_instant,started_at,status,error from executions where job_id='8935b4b3eda1' order by started_at desc limit 3;"` 拿失败原文（比翻 cron 输出准确）；② `draft/batchget` 确认当天草稿是否已存在——已存在就按 [references/wechat-draft-refresh.md](references/wechat-draft-refresh.md) 用 `draft/update` 原地刷新，重跑 `--create-draft` 会多出一份同标题草稿。列草稿用技能目录下的脚本环境（该模块的类名是 **`WeChatAPIClient`**，写成 `WeChatClient` 会 ImportError）：

  ```bash
  cd ~/.hermes/skills/felix-skills/skills/ai-news-fetcher && /opt/homebrew/bin/python3 - <<'PY'
  import sys, datetime
  sys.path.insert(0, '/Users/felix/.hermes/skills/felix-skills/skills/aicoding-news-weekly/scripts')
  from dotenv import load_dotenv; load_dotenv('.env')
  from wechat_api_client import WeChatAPIClient
  r = WeChatAPIClient()._api_call('POST', 'draft/batchget', json={'offset':0,'count':20,'no_content':1})
  for it in r.get('item', []):
      print(datetime.datetime.fromtimestamp(it['update_time']).strftime('%m-%d %H:%M'), it['content']['news_item'][0]['title'], it['media_id'][:16])
  PY
  ```

  当天标题不在列表里 = 没建过，可以跑；已在 = 走原地刷新。
- **`48001 api unauthorized`（freepublish / 已发布列表）是预期结果，不要修**：该号未授权群发接口，日报的终点就是微信公众号**草稿箱**，群发由用户在后台手动点；发布脚本天然只建草稿，不要为绕开它改造发布链路。
- 获取失败时先检查 RSS 服务和网络；AI 分类或热点失败时查看脚本日志中的模型降级信息。
