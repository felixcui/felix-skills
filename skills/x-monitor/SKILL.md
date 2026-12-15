---
name: x-monitor
description: 监控指定 X 用户的新推文，生成中文总结后通过飞书发送给 Felix。
---

# X (Twitter) 用户动态监控

监控指定 X 用户的新推文，生成中文总结后通过飞书发送给 Felix。

## 监控用户列表

配置文件：`scripts/users.txt`，每行一个用户名（不含@）。

## 依赖

- **twitter**（`/Users/felix/.local/bin/twitter`）：通过 `twitter user-posts <username> --max 1 --json` 获取用户最新推文
- **opencli**（`/opt/homebrew/bin/opencli`）：备用工具（需要 Chrome Browser Bridge 扩展）
- ⚠️ `twitter user-posts` 命令不稳定，经常超时无响应，每次运行能成功抓取的用户数量会有波动，属于已知问题
- ⚠️ `twitter user-posts` 认证失败时返回 `not_authenticated`，但 `fetch_new_tweets.py` 会**静默跳过**该用户（返回空数组），导致 cron 报告"暂无新推文"而非报错。这是已知缺陷，容易掩盖认证问题
- ⚠️ opencli 需要 Chrome Browser Bridge 扩展连接，未连接时所有命令返回 `BROWSER_CONNECT` 错误（exit code 69）

## 执行方式

### 步骤1：抓取推文数据

```bash
/opt/homebrew/bin/python3 scripts/fetch_new_tweets.py
```

- 无新推文时输出 `NO_NEW_TWEETS` 并退出码 1
- 有数据时输出 JSON 到 stdout，同时写入 `/tmp/x-monitor-new-tweets.json`

### 步骤2：生成中文总结并格式化输出

```bash
/opt/homebrew/bin/python3 scripts/summarize_tweets.py /tmp/x-monitor-new-tweets.json --batch
```

- 脚本自动调用 LLM（降级链：技能 .env 主模型 → 技能 .env deepseek → 规则摘要）对每条推文生成中文总结
- 优先使用批量模式（多条推文合并为一个 API 调用），失败时自动降级为规则摘要
- 输出格式化的飞书消息（中文总结 + 链接）
- 同时保存带摘要的 JSON（`-summarized.json` 后缀）
- LLM 配置只读技能目录 `.env`（`OPENAI_*` 主模型、`DEEPSEEK_*` 备用），**不读** Hermes config.yaml
- 调用推理模型时自动带 `enable_thinking=false`（端点不支持时回退重试），避免思考内容泄漏进摘要

## 数据格式

JSON 数组，每条推文包含：
```json
{
  "id": "推文ID",
  "text": "推文全文",
  "author": "screenName",
  "author_name": "显示名称",
  "likes": 0, "retweets": 0, "replies": 0, "views": 0,
  "created_at": "2026-04-21T07:30:00Z",
  "url": "https://x.com/user/status/id",
  "is_retweet": false
}
```

## 飞书消息格式

无论有无新推文，都必须输出内容（不要用 `[SILENT]`）。

格式为**中文内容总结 + 链接**，不展示推文原文正文。

### 有新推文时

```
🐦 X 动态监控 | 4月21日 07:00
━━━━━━━━━━━━━━━━━━

@dotey（宝玉）
中文内容总结（1-2句话，概括核心内容）
🔗 <https://x.com/dotey/status/xxx>

@op7418（op7418）
中文内容总结（1-2句话，概括核心内容）
🔗 <https://x.com/op7418/status/xxx>

━━━━━━━━━━━━━━━━━━
```

### 无新推文时

```
🐦 X 动态监控 | 4月21日 07:00
暂无新推文
```

⚠️ URL 必须用尖括号包裹：<https://x.com/user/status/id>，避免飞书截断超链接可点击区域。

规则：
- 每条推文只输出中文总结 + 链接，**不要输出原文正文**
- 中文总结 1-2 句话，概括核心内容
- 转发推文标注「🔄 转发自 @原作者（由 @转发者 转发）」，链接指向原作者
- **无新推文时也要汇报**，不要使用 [SILENT]

## 状态管理

- 每个用户的最后一条推文 ID 保存在 `tmp/x-monitor-states/{username}-last-tweet.txt`
- 每次运行时比对，相同则跳过

## Cron 任务投递方式

**使用 `deliver: origin`**，让系统自动投递到当前会话，不要用 lark-cli 手动发送。

```yaml
deliver: origin
```

- ❌ 不要使用 `lark-cli im +messages-send`（会造成重复发送、且消息到私聊而非当前会话）
- ❌ 不要输出 `[SILENT]`（用户要求无新推文时也要汇报）
- ✅ 直接将格式化好的内容作为最终输出，系统会自动投递

## Troubleshooting

- 如果 cron 作业显示 `ok` 但你没收到消息，先检查本次是否实际返回了 `NO_NEW_TWEETS`，因为这种情况下按规则不会发送任何飞书内容。
- 如果本次有新推文但没收到飞书，重点排查外层发送步骤，而不是抓取脚本本身。
- 状态文件会阻止重复推送同一条推文。
- `lark-cli im +messages-send` 报 `validation` 错误：检查是否缺少 `--as bot` 参数。
- **twitter CLI 返回嵌套结构**：`author` 是 dict（含 `screenName`/`name`），`metrics` 是 dict（含 `likes`/`retweets`/`views`/`bookmarks`），有 `createdAtISO` 时间字段。`parse_tweet()` 已适配此结构。如果 twitter CLI 更新了输出格式，优先检查 `parse_tweet` 函数。
- **转推（retweet）处理**：`twitter user-posts` 返回的 `id` 和 `author` 都是**原作者**的信息，被监控账号在 `retweetedBy` 字段。因此 `fetch_new_tweets.py` 用原作者拼 URL（`https://x.com/<原作者>/status/<id>`），并输出 `retweet_from`（原作者）与 `retweeted_by`（转发者）两个字段。若 URL 用被监控账号拼接会 404。
- **输出完整展示**：`format_user_tweets` 默认完整展示全部新推文，仅保留 `XMON_MAX_TWEETS`（默认 50）作为极端情况的安全上限；不要把它改回硬编码的 10 条截断。
- **twitter CLI 认证失效（静默失败）**：twitter CLI 依赖浏览器 cookies 认证，cookies 过期或 Keychain 权限被拒绝时，`user-posts` 返回 `{"ok": false, "error": {"code": "not_authenticated"}}`。但 `fetch_new_tweets.py` 会将其静默处理为「无新推文」（输出 `NO_NEW_TWEETS`）——与真正无内容的输出完全一致，**无法区分认证失败和真的无新推文**。诊断方法：手动运行 `twitter user-posts <username> --max 1 --json`，如果看到 `not_authenticated` 错误，说明需要重新认证。修复：在浏览器中重新登录 x.com，或授权 Keychain 访问（钥匙串访问 → 搜索 "Safe Storage" → 添加终端应用）。

## ⚠️ Cron 模式限制

- **`execute_code` 在 cron 中被禁用**：cron 任务无用户在场审批，`execute_code` 调用会被拦截（`"cron jobs run without a user present to approve it"`）。格式化推文数据时必须使用 `terminal` 内联 Python 或直接拼接，不要用 `execute_code`。
- **`terminal` 内联 Python 的 shell 转义**：`terminal` 中写 Python 时，字符串中的引号和 `$` 需要转义，复杂格式化容易出错。推荐方案：先将 JSON 落盘到 `/tmp/`（脚本已自动写入），再用 `/opt/homebrew/bin/python3 -c "import json; ..." $(cat /tmp/file.json)` 读取并格式化。

## Cron 任务

任务名：`x-users-monitor-AM` / `x-users-monitor-PM`
- 调度：每天 11:30、18:00（**AM 已按用户要求暂停，当前仅 18:00 运行**）
- Agent 执行步骤：
  1. cd /Users/felix/.hermes/skills/felix-skills/skills/x-monitor
  2. 运行 `/opt/homebrew/bin/python3 scripts/fetch_new_tweets.py` 获取用户新推文
  3. 如有新推文，运行 `/opt/homebrew/bin/python3 scripts/summarize_tweets.py /tmp/x-monitor-new-tweets.json --batch` 生成中文总结
  4. 将脚本输出直接作为最终输出（系统会自动投递）
  5. 始终推送（即使无新内容也要汇报）