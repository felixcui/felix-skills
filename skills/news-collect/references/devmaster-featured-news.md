# devmaster 精选资讯库（featured-news）写入细节

`collect_v2.py` 第 5 步 `ingest_to_featured_news()` 的补充细节，仅涉及这一路时阅读。

## 接口

- `POST https://devmaster.cn/api/featured-news/ingest`，`Authorization: Bearer $FEATURED_NEWS_INGEST_TOKEN`（token 在 `news-collect/.env`）。
- body：`{"items": [{externalId, title, url, description, source, category, tool?}]}`。
- 响应：`{"code":0,"msg":"success","data":{"received":1,"inserted":1,"skipped":0}}`；同 `externalId` 重发是 `inserted:0, skipped:1`。
- `GET https://devmaster.cn/api/featured-news` 可回读列表（`items[].id`）；只有 POST/OPTIONS，**没有 update/delete 接口**。

## 关键事实与坑

- `externalId` 按 URL sha1 前 16 位（`news-collect:<hex>`）→ 同一 URL 天然幂等；手工补写时复用同一规则，不要另起前缀。
- 列表里已有从飞书多维表格同步来的记录（id 形如 `reczz…`），API 写入的记录 id 是 `api:<externalId>`；接口**只按 externalId 去重、不按 url 去重**，同篇会出两条。用户已明确「飞书和 API 都保留」「数据库里重复没关系」——不要为了去重删任一路，也不要尝试清理 `api:` 残留。
- **摘要时序坑**：脚本跑完时已把自动摘要（通常 100–250 字）写进 devmaster，之后才轮到人工改写摘要并回填飞书表。因无 update 接口，devmaster 那条只能是自动摘要；想两边一致，要么接受，要么把改写放到 push 之前做。回执里如实告知用户，别假装已同步。
- **422「精选资讯数据校验失败」= 字段不合格，不是接口坏了**：最常见是 `items.0.title Invalid input`——`og:title` 被塞进整篇正文（标题 1000+ 字）就会撞上。先按 SKILL.md「og:title 被塞进整篇正文」把标题/来源改对，再单独调一次 `ingest_to_featured_news(title, url, summary, source, category)` 补写；因 422 那次没写进去，同 URL 会 `inserted:1`。
- 写入失败（token 未配、HTTP 错）只打印 `❌ devmaster 入库失败 …`，不 `sys.exit`，不影响飞书与 IMA 那两个已成功的步骤，退出码仍是 0。
- **分类在写入那一刻就冻结**：`description` 与 `category` 一起 POST 过去，接口没有 update，事后无论怎么改飞书表那一侧，devmaster 里仍是脚本原始判定。所以人工改 `category` 之前先问一句“要不要两处一致”——要一致就跟着 devmaster 已写入的值（`GET` 列表里看到的那条），否则回执里明说两处分歧，别让用户以为改了表就全站生效。
- **验证是否写进去用列表回读**：一次完整跑完的终端输出常被 `tail` 截掉 `[5/6]` 行，判断成功与否看 `curl -sS 'https://devmaster.cn/api/featured-news?limit=3'` 里最新一条的 `id` 是否为新出现的 `api:news-collect:<sha1前16位>`（同时能顺便拿到它冻结的 category）。
- `--no-push` 时跳过这一步，不写 devmaster（也不写飞书、不写 IMA）。
