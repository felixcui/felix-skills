#!/usr/bin/env python3
"""
News Collect V2 简化版 - 支持上传到 NotebookLM
功能：抓取文章 → 生成摘要 → 推送飞书 → 上传NotebookLM
"""
import sys
import re
import json
import html
import urllib.request
import urllib.parse
import argparse
import subprocess
import requests
import yaml
from datetime import datetime
from pathlib import Path
from bs4 import BeautifulSoup

# ============ 配置 ============
# 飞书多维表格配置
FEISHU_BASE_TOKEN = "Tn1vbRQyraNFvAstbqicUlIJnue"
FEISHU_TABLE_ID = "tblXp6DHjQPomXbv"
# +record-batch-create --json 的 fields 使用字段名
FEISHU_FIELDS = ["title", "link", "description", "source", "category", "updatetime"]
NOTEBOOKLM_CMD = "notebooklm"
NOTEBOOK_NAME = "AI 资讯 V3"
NOTEBOOK_ID = "b08626a7-cda5-4dd2-b0e7-536eafb48274"

# IMA 知识库配置
IMA_KB_ENABLED = True
# IMA 于 2026-10 换了 ID 格式：旧 base64 串（AGoC…=）已失效，用它会返回 code:220004 invalid knowledge_base_id
# 现行格式 ima_kb_XXXXXXXX；「AI资讯」= ima_kb_e7ouOFmL（查法见 references/ima-maintenance.md）
IMA_KB_ID = "ima_kb_e7ouOFmL"
IMA_CONFIG_PATH = Path.home() / ".config" / "ima"
IMA_API_BASE = "https://ima.qq.com"

# baoyu-fetch 路径（Chrome CDP，可绕过微信反爬）
BAOYU_FETCH = "/Users/felix/.hermes/skills/baoyu-url-to-markdown/scripts/baoyu-fetch"

# ============ 内容抓取 ============

def is_wechat_article(url):
    """判断是否是微信公众号文章"""
    return 'mp.weixin.qq.com' in url or 'weixin.qq.com' in url


def is_twitter_url(url):
    """判断是否是 Twitter/X 链接（包括 /i/article/ 长文链接）"""
    return bool(re.match(r'https?://(x\.com|twitter\.com)/\w+/status/\d+', url)) or \
           bool(re.match(r'https?://(x\.com|twitter\.com)/i/article/\d+', url))


def is_feishu_doc(url):
    """判断是否是飞书文档链接"""
    return 'feishu.cn/docx' in url or 'feishu.cn/wiki' in url


def fetch_feishu_doc(url):
    """抓取飞书文档 - 使用 lark-cli docs +fetch (v2 API)"""
    try:
        # v2 API 接受完整 URL 或 token，直接传入即可
        result = subprocess.run(
            ['lark-cli', 'docs', '+fetch', '--doc', url,
             '--scope', 'full', '--doc-format', 'markdown',
             '--format', 'json', '--as', 'user'],
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            stderr = result.stderr.strip()
            # stderr 可能包含 hint，提取实际错误
            return {"error": f"lark-cli 调用失败: {stderr}"}

        try:
            resp = json.loads(result.stdout)
        except json.JSONDecodeError:
            return {"error": f"lark-cli 返回非 JSON: {result.stdout[:200]}"}

        if not resp.get('ok'):
            return {"error": f"lark-cli API 错误: {resp}"}

        # v2 返回结构: data.document.content (markdown/xml 字符串)
        doc_data = resp.get('data', {}).get('document', {})
        content = doc_data.get('content', '')

        if not content or not content.strip():
            return {"error": "飞书文档内容为空（可能无权限访问）"}

        # v2 返回的 markdown 格式，content 以 <title> 开头
        # 从 content 中提取标题
        doc_title = ""
        title_match = re.match(r'<title>(.*?)</title>', content)
        if title_match:
            doc_title = title_match.group(1).strip()
            content = content[title_match.end():]

        # 如果 markdown 格式，清理飞书特殊标签
        all_markdown = content
        all_markdown = re.sub(r'<image[^/]*/>', '', all_markdown)
        all_markdown = re.sub(r'<view[^>]*>.*?</view>', '', all_markdown, flags=re.DOTALL)
        all_markdown = re.sub(r'<file[^/]*/>', '', all_markdown)
        all_markdown = re.sub(r'<mention-doc[^>]*>(.*?)</mention-doc>', r'\\1', all_markdown)
        # 清理其他飞书特殊标签
        all_markdown = re.sub(r'<whiteboard[^>]*>.*?</whiteboard>', '', all_markdown, flags=re.DOTALL)
        all_markdown = re.sub(r'<grid[^>]*>.*?</grid>', '', all_markdown, flags=re.DOTALL)
        all_markdown = re.sub(r'<column[^>]*/?>', '', all_markdown)
        # 修复 lark-cli 转义的 unicode
        all_markdown = all_markdown.replace('\\u003c', '<').replace('\\u003e', '>')
        all_markdown = all_markdown.replace('\\u0026', '&')

        # 从 markdown 中提取标题（如果 XML title 没拿到）
        if not doc_title:
            for line in all_markdown.split('\n'):
                if line.startswith('# '):
                    doc_title = line[2:].strip()
                    break
        if not doc_title:
            doc_title = "未知标题"

        return {
            "title": doc_title,
            "author": "",
            "source_name": "飞书文档",
            "publish_time": "",
            "content": all_markdown.strip(),
            "url": url
        }
    except subprocess.TimeoutExpired:
        return {"error": "lark-cli 超时"}
    except FileNotFoundError:
        return {"error": "lark-cli 未安装"}
    except Exception as e:
        return {"error": f"抓取失败: {str(e)}"}


def fetch_wechat_article(url):
    """抓取微信公众号文章"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=15)
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 提取标题
        title = soup.find('meta', property='og:title')
        title = title.get('content', '') if title else soup.find('h1').get_text() if soup.find('h1') else '未知标题'
        
        # 提取作者
        author = soup.find('meta', property='og:article:author')
        author = author.get('content', '未知作者') if author else '未知作者'
        
        # 提取正文
        content_div = soup.find('div', id='js_content')
        if not content_div:
            content_div = soup.find('div', class_='rich_media_content')
        
        if content_div:
            content = content_div.get_text('\n')
        else:
            content = "无法提取正文"
        
        return {
            "title": title,
            "author": author,
            "publish_time": "",
            "content": content,
            "url": url
        }
    except Exception as e:
        return {"error": f"抓取失败: {str(e)}"}





def _parse_baoyu_output(output, url):
    """解析 baoyu-fetch 的输出，返回标题/作者/正文或 None（验证码拦截）"""
    output = output.strip()
    metadata = {}
    body = output
    if output.startswith('---'):
        parts = output.split('---', 2)
        if len(parts) >= 3:
            yaml_str = parts[1].strip()
            try:
                metadata = yaml.safe_load(yaml_str) or {}
            except Exception:
                pass
            body = parts[2].strip()

    title = metadata.get("title") or ""
    raw_author = metadata.get("author") or ""
    source_name = metadata.get("siteName") or ""
    author = normalize_author(raw_author, fallback=source_name or "未知作者")
    if not source_name:
        source_name = author

    # 检测是否被验证码拦截（标题为"微信公众平台"或内容过短）
    if title == "微信公众平台" or len(body) < 100:
        return None

    return {
        "title": title or "未知标题",
        "author": author or "未知作者",
        "source_name": source_name,
        "publish_time": "",
        "content": body,
        "url": url
    }


def fetch_wechat_article_baoyu(url):
    """抓取微信公众号文章 - 使用 baoyu-fetch (Chrome CDP) 绕过反爬
    
    两步降级：
    1. 先尝试默认 headless 模式（快速，无交互等待）
    2. 如果被验证码拦截，改用 --wait-for interaction 模式（启动 Chrome GUI 等待验证通过）
    
    baoyu-fetch 默认输出 YAML frontmatter + markdown body。
    使用默认格式（非 --format json），因为在反爬场景下默认格式更可靠。
    """
    # 第一步：headless 快速尝试
    try:
        result = subprocess.run(
            [BAOYU_FETCH, url],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0 and result.stdout.strip():
            parsed = _parse_baoyu_output(result.stdout, url)
            if parsed:
                return parsed
            # headless 成功返回但被验证码拦截，继续第二步
            print("  ⚠️ headless 模式被验证码拦截，尝试交互模式...")
        else:
            print("  ⚠️ headless 模式失败，尝试交互模式...")
    except FileNotFoundError:
        return {"error": f"baoyu-fetch 未安装: {BAOYU_FETCH}"}
    except subprocess.TimeoutExpired:
        print("  ⚠️ headless 模式超时，尝试交互模式...")
    except Exception:
        print("  ⚠️ headless 模式异常，尝试交互模式...")
    
    # 第二步：交互模式（--wait-for interaction，等待验证码通过）
    try:
        result = subprocess.run(
            [BAOYU_FETCH, url, "--wait-for", "interaction", "--interaction-timeout", "120000"],
            capture_output=True,
            text=True,
            timeout=180  # 交互超时给更多时间
        )
        
        if result.returncode != 0:
            return {"error": f"baoyu-fetch 交互模式调用失败: {result.stderr}"}
        
        output = result.stdout.strip()
        if not output:
            return {"error": "baoyu-fetch 交互模式返回空内容"}
        
        parsed = _parse_baoyu_output(output, url)
        if parsed:
            return parsed
        
        return {"error": "baoyu-fetch 被微信验证码拦截（交互模式也未能通过）"}
    except subprocess.TimeoutExpired:
        return {"error": "baoyu-fetch 交互模式超时（180秒内未完成验证）"}
    except Exception as e:
        return {"error": f"baoyu-fetch 交互模式抓取失败: {str(e)}"}


def fetch_wechat_article_defuddle(url):
    """抓取微信公众号文章 - 使用 defuddle 获取 Markdown 内容
    
    降级链：defuddle → baoyu-fetch (Chrome CDP)
    """
    try:
        result = subprocess.run(
            ['defuddle', 'parse', '-j', '--md', url],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print("  ⚠️ defuddle 失败，降级到 baoyu-fetch...")
            return fetch_wechat_article_baoyu(url)
            
        data = json.loads(result.stdout.strip())
        
        # 检测反爬：defuddle 返回未知标题或空内容
        title = data.get("title") or ""
        content = data.get("content") or ""
        if title in ("未知标题", "") or len(content.strip()) < 100:
            print("  ⚠️ defuddle 抓取内容异常（反爬拦截），降级到 baoyu-fetch...")
            return fetch_wechat_article_baoyu(url)
        
        # 提取公众号名称（作为 source_name）
        source_name = data.get("site_name") or ""
        if not source_name:
            source_name = fetch_wechat_account_name(url)
        author = normalize_author(data.get("author"), fallback=source_name or "未知作者")
        
        return {
            "title": title,
            "author": author,
            "source_name": source_name,
            "publish_time": data.get("published") or "",
            "content": content,
            "url": url
        }
    except FileNotFoundError:
        print("  ⚠️ defuddle 未安装，降级到 baoyu-fetch...")
        return fetch_wechat_article_baoyu(url)
    except subprocess.TimeoutExpired:
        print("  ⚠️ defuddle 超时，降级到 baoyu-fetch...")
        return fetch_wechat_article_baoyu(url)
    except json.JSONDecodeError:
        print("  ⚠️ defuddle 返回异常，降级到 baoyu-fetch...")
        return fetch_wechat_article_baoyu(url)
    except Exception as e:
        print(f"  ⚠️ defuddle 异常({e})，降级到 baoyu-fetch...")
        return fetch_wechat_article_baoyu(url)


def fetch_wechat_account_name(url):
    """从微信文章页面提取公众号名称"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 方式1: og:article:tag 通常包含公众号名称
        og_tag = soup.find('meta', property='og:article:tag')
        if og_tag and og_tag.get('content'):
            return og_tag.get('content')
        
        # 方式2: 账号信息区域 nickname class
        nickname_el = soup.find('a', class_='rich_media_meta_nickname') or \
                      soup.find('span', class_='rich_media_meta_nickname') or \
                      soup.find('a', attrs={'id': 'js_name'}) or \
                      soup.find('a', attrs={'id': 'profileBt'})
        if nickname_el:
            return nickname_el.get_text(strip=True)
        
        return ""
    except Exception:
        return ""


def fetch_generic_article(url):
    """抓取普通网页内容"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        req = urllib.request.Request(url, headers=headers)
        
        with urllib.request.urlopen(req, timeout=30) as response:
            content_type = response.headers.get('Content-Type', '')
            encoding = 'utf-8'
            if 'charset=' in content_type:
                encoding = content_type.split('charset=')[1].split(';')[0].strip()
            html = response.read().decode(encoding, errors='ignore')
        
        # 提取标题
        title_match = re.search(r'<title[^>]*>(.*?)</title>', html, re.DOTALL | re.IGNORECASE)
        title = re.sub(r'\s+', ' ', title_match.group(1).strip()) if title_match else ""
        
        # 提取正文
        content_selectors = [
            r'<article[^>]*>(.*?)</article>',
            r'<div[^>]*class="[^"]*content[^"]*"[^>]*>(.*?)</div>',
            r'<div[^>]*id="content"[^>]*>(.*?)</div>',
        ]
        
        content = ""
        for pattern in content_selectors:
            match = re.search(pattern, html, re.DOTALL | re.IGNORECASE)
            if match:
                content = re.sub(r'<[^>]+>', ' ', match.group(1))
                content = re.sub(r'\s+', ' ', content).strip()
                if len(content) > 200:
                    break
        
        # 提取网站名称（域名）
        from urllib.parse import urlparse
        parsed = urlparse(url)
        site_name = parsed.netloc.replace('www.', '').split('.')[0].capitalize()
        
        return {
            "title": title,
            "author": "",
            "source_name": site_name,
            "publish_time": "",
            "content": content,
            "url": url
        }
    except Exception as e:
        return {"error": f"抓取失败: {str(e)}"}


TWITTER_CLI = "/Users/felix/.local/bin/twitter"


# 作者名里出现的这些词 = 页面上的按钮/引导文案被误当成了作者（如「点这里关注→」「未知作者」）
AUTHOR_NOISE_PATTERNS = (
    "关注", "点击", "长按", "扫码", "阅读原文", "预览", "标签不可点", "分享", "收藏",
    "点赞", "在看", "投稿", "转载", "登录", "打开", "查看全文", "更多",
    "未知作者", "未知", "微信公众平台", "公众号", "→", "->",
)


def normalize_author(raw, fallback="未知作者"):
    """清洗作者名：解码 HTML 实体 → 去掉引导/按钮噪声 → 取不到就用 fallback（一般是公众号名）。

    抓取端的 author 字段不可信：defuddle/baoyu 有时会把「点这里关注→」这类
    按钮文案当成作者名，也会把 `&amp;` 之类实体原样带出来。作者名是给人看的，
    宁可回退成公众号名，也不要写脏值进飞书表格和本地 md。
    """
    name = html.unescape(str(raw or "")).strip()
    fb = html.unescape(str(fallback or "")).strip()
    # 兜底值本身也可能是脏的（如页面只给了「微信公众平台」），这时候宁可写「未知作者」
    if not fb or any(p.lower() in fb.lower() for p in AUTHOR_NOISE_PATTERNS):
        fb = "未知作者"
    name = re.sub(r"^(作者|文|文/|By|by)\s*[:：/]\s*", "", name).strip()
    name = name.strip(" \t　|·-—>→")
    if not name or len(name) > 30:
        return fb
    low = name.lower()
    if any(p.lower() in low for p in AUTHOR_NOISE_PATTERNS):
        return fb
    if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", name):
        return fb
    return name


def _parse_twitter_timestamp(ts_str):
    """解析 twitter CLI 的时间戳（支持 ISO 格式和 Unix 时间戳）"""
    if not ts_str:
        return ""
    # ISO 格式: 2026-05-08T17:56:30+00:00
    if "T" in str(ts_str):
        try:
            from datetime import timezone
            dt = datetime.fromisoformat(str(ts_str))
            if dt.tzinfo:
                dt = dt.astimezone(timezone.utc).astimezone()
            return dt.strftime('%Y-%m-%d %H:%M:%S')
        except (ValueError, TypeError):
            pass
    # 回退到原始 format_timestamp
    return format_timestamp(ts_str)


def fetch_twitter_tweet(url):
    """使用 twitter CLI 获取推文内容（支持普通推文和 X Article 长文）"""
    # 如果是 /i/article/ 链接，需要先获取对应的 status URL
    fetch_url = url
    if "/i/article/" in url:
        # twitter CLI 的 tweet 子命令需要 status URL，尝试直接用 article URL
        # 如果失败，会回退到错误提示
        pass

    try:
        result = subprocess.run(
            [TWITTER_CLI, "tweet", fetch_url, "--json"],
            capture_output=True,
            text=True,
            timeout=60
        )
        if result.returncode != 0 or not result.stdout.strip():
            return {"error": f"twitter CLI 获取失败: {result.stderr.strip() or '未知错误'}"}

        data = json.loads(result.stdout.strip())
        tweet_list = data.get("data", data)
        if isinstance(tweet_list, list) and tweet_list:
            tweet_data = tweet_list[0]
        elif isinstance(tweet_list, dict):
            tweet_data = tweet_list
        else:
            return {"error": "twitter CLI 未返回有效推文数据（可能推文不存在或不可访问）"}

        author_info = tweet_data.get("author", {})
        screen_name = author_info.get("screenName", "")
        author_name = author_info.get("name", "")

        # 判断是否为 X Article 长文
        article_title = tweet_data.get("articleTitle")
        article_text = tweet_data.get("articleText")

        if article_title and article_text:
            # Article 类型：使用完整长文内容
            title = article_title
            content = article_text
        else:
            # 普通推文：使用 text 字段
            title = f"@{screen_name} 的推文"
            content = tweet_data.get("text", "")

        # 补充 metrics 信息到 content 末尾
        metrics = tweet_data.get("metrics", {})
        likes = metrics.get("likes", 0)
        retweets = metrics.get("retweets", 0)
        views = metrics.get("views", 0)
        bookmarks = metrics.get("bookmarks", 0)
        if any([likes, retweets, views, bookmarks]):
            content += f"\n\n---\n📊 互动数据：❤️ {likes} | 🔁 {retweets} | 👁 {views} | 🔖 {bookmarks}"

        return {
            "title": title,
            "author": f"{author_name} (@{screen_name})",
            "source_name": f"X: @{screen_name}",
            "publish_time": _parse_twitter_timestamp(tweet_data.get("createdAtISO", "")),
            "content": content,
            "url": url
        }
    except FileNotFoundError:
        return {"error": f"twitter CLI 未找到: {TWITTER_CLI}"}
    except subprocess.TimeoutExpired:
        return {"error": "twitter CLI 超时（60s）"}
    except json.JSONDecodeError as e:
        return {"error": f"twitter CLI 返回无效 JSON: {str(e)}"}
    except Exception as e:
        return {"error": f"twitter CLI 错误: {str(e)}"}


def format_timestamp(timestamp_str):
    """将时间戳转换为可读格式"""
    try:
        timestamp = int(timestamp_str)
        if timestamp > 1000000000000:  # 毫秒级
            dt = datetime.fromtimestamp(timestamp / 1000)
        else:  # 秒级
            dt = datetime.fromtimestamp(timestamp)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError, TypeError):
        return timestamp_str


def fetch_article(url):
    """统一抓取文章接口"""
    if is_twitter_url(url):
        return fetch_twitter_tweet(url)
    if is_wechat_article(url):
        return fetch_wechat_article_defuddle(url)
    if is_feishu_doc(url):
        return fetch_feishu_doc(url)
    return fetch_generic_article(url)


# ============ 摘要生成 ============

def _load_hermes_config():
    """从 Hermes 配置文件加载 LLM API 配置"""
    config_paths = [
        Path.home() / ".hermes" / "config.yaml",
        Path.home() / ".hermes" / "config.yml",
    ]
    for p in config_paths:
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
    return {}

# 摘要超长时允许的最大超出字数（宁可超出几个字，也不从句子中间劈开）
SUMMARY_TRUNCATION_TOLERANCE = 40


def _normalize_ending(text):
    """统一摘要结尾标点为句号。"""
    text = text.strip()
    if not text:
        return text
    if text[-1] in '！？!?':
        text = text[:-1] + '。'
    elif not text.endswith('。'):
        text = text.rstrip('.') + '。'
    return text


def _truncate_to_sentence(text, max_length, tolerance=SUMMARY_TRUNCATION_TOLERANCE):
    """超长摘要按整句截断。

    优先在「max_length + tolerance」字以内取最后一个句末标点并整句保留——
    宁可超出几个字，也不把句子从中间劈开（旧实现按字符硬切，会产出
    「…能否稳定产。」这类残缺结尾）。窗口内找不到句末标点时依次回退：
    上限以内的句末标点 → 窗口内的分句标点（补句号）→ 硬切补句号。
    """
    if not text:
        return text
    text = text.strip()
    if len(text) <= max_length:
        return text

    sentence_ends = '。！？!?'
    clause_ends = '；;，,、'
    window = text[:max_length + tolerance]

    # 1) 上限 + tolerance 内最后一个句末标点（允许略微超长，保证整句完整）
    idx = max(window.rfind(ch) for ch in sentence_ends)
    if idx > 0:
        return _normalize_ending(window[:idx + 1])

    # 2) 窗口内没有句末标点：退到上限以内的最后一个句末标点
    head = text[:max_length]
    idx = max(head.rfind(ch) for ch in sentence_ends)
    if idx > 0:
        return _normalize_ending(head[:idx + 1])

    # 3) 再退到窗口内的最后一个分句标点，去掉该标点后补句号
    idx = max(window.rfind(ch) for ch in clause_ends)
    if idx > 0:
        return window[:idx].rstrip() + '。'

    # 4) 兜底：无任何标点可用，硬切后补句号
    return head.rstrip('。！？!?；;，,、 ') + '。'


def _extract_summary_from_thinking(raw_text, max_length):
    """尝试从 LLM 输出的分析/思考过程中提取有效摘要段落。
    
    GLM 等推理模型可能先输出分析过程再给结论，或整段都是分析但其中
    蕴含可用信息。本函数尝试多种策略提取：
    1. 寻找「摘要」「结论」「总结」「概括」标记后的段落
    2. 过滤掉编号分析行后拼接剩余叙述性段落
    3. 提取最后一段较长的叙述性文本作为兜底
    """
    if not raw_text or len(raw_text) < 30:
        return None
    
    lines = raw_text.strip().split('\n')
    
    # 策略1：寻找明确的摘要/结论标记
    markers = [r'(摘要|总结|结论|概括|一句话|简而言之|总而言之)[：:～~]']
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        for m in markers:
            match = re.search(m, line_stripped)
            if match:
                # 提取标记后的内容
                after_marker = line_stripped[match.end():].strip()
                # 清理格式标记
                after_marker = re.sub(r'\*{2,}', '', after_marker)
                if len(after_marker) > 20:
                    return after_marker
                # 如果标记行本身内容少，取后续行
                rest = '\n'.join(l.strip() for l in lines[i+1:] if l.strip() and len(l.strip()) > 10)
                rest = re.sub(r'\*{2,}', '', rest)
                if len(rest) > 20:
                    return rest
    
    # 策略2：过滤掉编号分析行（如 "1. **分析文章主题**"），拼接剩余叙述段落
    analysis_line_re = re.compile(
        r'^\s*\d+[\.\、．]\s*\*{0,2}(分析|任务|长度|格式|内容|约束|要求|'
        r'步骤|方法|要点|结构|背景|核心|关键|主要|特点|目标|思路|方向)'
    )
    narrative_lines = []
    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            continue
        if analysis_line_re.match(line_stripped):
            continue
        # 跳过纯编号行（如 "1." 或 "2、" 后面很短）
        if re.match(r'^\s*\d+[\.\、．]\s*\*{0,2}.{0,15}\*{0,2}\s*$', line_stripped):
            continue
        # 跳过格式指令行（如 "格式要求"、"输出格式"）
        if re.match(r'^\s*\*{0,2}(输出|格式|要求|限制|注意|确保|必须|不要)[：:]', line_stripped):
            continue
        cleaned = re.sub(r'\*{2,}', '', line_stripped)
        if len(cleaned) > 10:
            narrative_lines.append(cleaned)
    
    narrative_text = ' '.join(narrative_lines).strip()
    if len(narrative_text) > 30:
        narrative_text = _normalize_ending(_truncate_to_sentence(narrative_text, max_length))
        return narrative_text
    
    # 策略3：提取最后一段较长的连续文本
    paragraphs = [l.strip() for l in lines if len(l.strip()) > 30]
    if paragraphs:
        last_para = re.sub(r'\*{2,}', '', paragraphs[-1])
        if len(last_para) > 30:
            return _normalize_ending(last_para)
    
    return None


def _is_thinking_leak(text):
    """检测 LLM 输出是否是分析/思考过程而非实际摘要。"""
    if not text:
        return False
    stripped = text.strip()
    
    # 编号分析行开头（推理模型典型输出）
    if re.match(r'^\s*\d+[\.\、．]\s*\*{0,2}(分析|任务|长度|格式|内容|约束|要求|步骤|方法|要点|结构|背景|核心|关键|主要|特点|目标|思路|方向)', stripped):
        return True
    
    # 多行中超过 50% 是编号分析行
    lines = [l.strip() for l in stripped.split('\n') if l.strip()]
    if len(lines) >= 3:
        analysis_count = sum(
            1 for l in lines
            if re.match(r'^\s*\d+[\.\、．]\s*\*{0,2}(分析|任务|长度|格式|内容|约束|要求|步骤|方法|要点|结构|背景|核心|关键|主要|特点)', l)
        )
        if analysis_count / len(lines) > 0.5:
            return True
    
    return False


def _strip_markdown_markup(text: str) -> str:
    """去掉 Markdown 标记，摘要只保留纯文本。

    飞书多维表格 description 与飞书消息都不渲染 Markdown，
    模型只要输出 **加粗** 就会原样显示星号，所以在源头剥干净。
    """
    if not text:
        return ""
    s = text
    # 代码块 / 行内代码
    s = re.sub(r'```.*?```', '', s, flags=re.S)
    s = s.replace('`', '')
    # 图片、链接：保留文字
    s = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', s)
    s = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', s)
    # 标题 / 引用 / 列表符号（行首）
    s = re.sub(r'(?m)^\s{0,3}#{1,6}\s*', '', s)
    s = re.sub(r'(?m)^\s{0,3}>\s*', '', s)
    s = re.sub(r'(?m)^\s{0,3}[-*+]\s+', '', s)
    s = re.sub(r'(?m)^\s{0,3}\d+[.)]\s+', '', s)
    # 强调标记：** __ * _ ~~
    s = re.sub(r'\*{1,3}', '', s)
    s = re.sub(r'_{2,}', '', s)
    s = s.replace('~~', '')
    # 分隔线
    s = re.sub(r'(?m)^\s*[-*_]{3,}\s*$', '', s)
    # 残留空白
    s = re.sub(r'[ \t]{2,}', ' ', s)
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def _call_llm_for_summary(api_key, base_url, model_name, prompt, max_length):
    """调用 LLM API 生成摘要的通用函数，返回摘要字符串或 None"""
    chat_url = base_url.rstrip("/")
    if not chat_url.endswith("/chat/completions"):
        chat_url = chat_url.rstrip("/") + "/chat/completions"

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
        "temperature": 0.3,
    }
    # 推理模型（如 deepseek-v4.1-flash）默认会输出 reasoning_content，
    # 既容易把思考过程泄漏进摘要，又会吃掉 max_tokens。优先请求关闭思考。
    payload_thinking_off = dict(payload, enable_thinking=False)

    resp = requests.post(
        chat_url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload_thinking_off,
        timeout=60,
    )
    if resp.status_code != 200:
        # 端点不支持 enable_thinking 参数时回退重试
        resp = requests.post(
            chat_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )

    if resp.status_code == 200:
        msg = resp.json()["choices"][0]["message"]
        summary = msg.get("content", "").strip() or msg.get("reasoning_content", "").strip()
        # 清理摘要
        summary = re.sub(r'^["\']|["\']$', '', summary)
        summary = re.sub(r'^(摘要|总结)[:：]?\s*', '', summary)
        summary = re.sub(r'\.{3}', '', summary)
        summary = re.sub(r'…', '', summary)
        # 去掉 Markdown 标记（飞书不渲染，星号会原样露出）
        summary = _strip_markdown_markup(summary)

        # 检测思考泄漏：尝试从分析过程中提取有效摘要
        if _is_thinking_leak(summary):
            extracted = _extract_summary_from_thinking(summary, max_length)
            if extracted:
                print(f"   ℹ️ LLM 输出包含分析过程，已自动提取摘要 ({len(extracted)}字)")
                return _strip_markdown_markup(extracted)
            return None

        if len(summary) > 50:
            return _normalize_ending(_truncate_to_sentence(summary, max_length))
    return None


def generate_summary_with_glm(content, title="", max_length=200):
    """使用 GLM API 生成文章摘要，失败时自动降级到 deepseek-v4-flash，再失败用规则"""
    if not content:
        return ""

    content = content.strip()[:2000]

    prompt = f"""请用一段话概括以下文章的核心内容，{max_length}字以内，以句号结尾。
直接输出摘要正文，禁止输出分析步骤、编号列表或任何元描述。
只输出纯文本：不要使用任何 Markdown 标记（不要 **加粗**、不要 # 标题、不要 - 或 1. 列表、不要 `代码`、不要表格），也不要分点。

标题：{title}

正文：
{content}

摘要："""

    # ---- 第1优先：Hermes 主模型（从 .env 读取）----
    try:
        skill_env_path = Path(__file__).resolve().parent.parent / ".env"
        api_key, base_url, model_name = "", "https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1", "deepseek-v4.1-flash"
        if skill_env_path.exists():
            for line in skill_env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("OPENAI_API_KEY="):
                    api_key = line.split("=", 1)[1].strip()
                elif line.startswith("OPENAI_BASE_URL="):
                    base_url = line.split("=", 1)[1].strip()
                elif line.startswith("OPENAI_MODEL="):
                    model_name = line.split("=", 1)[1].strip()

        if api_key:
            print(f"   使用主模型 ({model_name}) 生成摘要...")
            summary = _call_llm_for_summary(api_key, base_url, model_name, prompt, max_length)
            if summary:
                print(f"   使用主模型 生成摘要 ({len(summary)}字)")
                return summary
            else:
                print(f"   ⚠️ 主模型返回无效内容，尝试 deepseek-v4-flash...")
        else:
            print("   ⚠️ 主模型 API key 未配置，尝试 deepseek-v4-flash...")
    except Exception as e:
        print(f"   ⚠️ 主模型不可用: {e}，尝试 deepseek-v4-flash...")

    # ---- 第2优先：deepseek-v4-flash（优先读 news-collect/.env 的 DEEPSEEK_*，回退到 Hermes 环境配置）----
    try:
        ds_env_path = Path(__file__).resolve().parent.parent / ".env"
        ds_key, ds_url, ds_model = "", "https://api.deepseek.com", "deepseek-v4-flash"
        if ds_env_path.exists():
            for line in ds_env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    ds_key = line.split("=", 1)[1].strip()
                elif line.startswith("DEEPSEEK_BASE_URL="):
                    ds_url = line.split("=", 1)[1].strip()
        if not ds_key:
            ds_env_path = Path.home() / ".hermes" / ".env"
            if ds_env_path.exists():
                for line in ds_env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("DEEPSEEK_API_KEY="):
                        ds_key = line.split("=", 1)[1].strip()
                    elif line.startswith("DEEPSEEK_BASE_URL="):
                        ds_url = line.split("=", 1)[1].strip()
        if ds_key:
            print(f"   使用 deepseek-v4-flash ({ds_model}) 生成摘要...")
            summary = _call_llm_for_summary(ds_key, ds_url, ds_model, prompt, max_length)
            if summary:
                print(f"   使用 deepseek-v4-flash 生成摘要 ({len(summary)}字)")
                return summary
            else:
                print("   ⚠️ deepseek-v4-flash 返回无效内容，使用规则生成...")
        else:
            print("   ⚠️ DEEPSEEK_API_KEY 未配置，使用规则生成...")
    except Exception as e:
        print(f"   ⚠️ deepseek-v4-flash 不可用: {e}")

    # ---- 最终降级：规则摘要 ----
    return generate_summary_rule_based(content, title, max_length)



def generate_summary_with_llm(content, title="", max_length=200, engine="glm"):
    """使用指定 LLM 引擎生成文章摘要

    engine: "glm" (默认) | "rule"
    """
    if engine == "rule":
        return _strip_markdown_markup(generate_summary_rule_based(content, title, max_length))
    else:
        # 默认使用 GLM
        return _strip_markdown_markup(generate_summary_with_glm(content, title, max_length))


def _clean_content_for_summary(content):
    """清洗正文内容，去除作者行、编辑行、格式标记等噪声"""
    if not content:
        return ""
    
    lines = content.split('\n')
    cleaned_lines = []
    
    # 需要跳过的噪声模式
    noise_patterns = [
        # 作者/编辑行：** 作者｜xxx** / **编辑｜ **xxx****（仅匹配短行，长行做行内清洗）
        # 图片链接
        r'^!\[.*?\]\(.*?\)$',
        # 空行/纯空白
        r'^\s*$',
        # 阅读器交互文本："在小说阅读器读本章" / "去阅读"
        r'^(在.*阅读器|去阅读|展开全文|阅读原文|点击阅读)',
        # 微信公众号底部交互元素
        r'^(赞|在看|分享|收藏|喜欢|打赏|投诉|举报)',
        # 纯 emoji 行
        r'^[\s]*[🦞📝🛠️💡🔥⭐✨✅❌📌🎯📊💪⚡🌟💎🎁❤️👇🎉🏆💬🔔🔗📱💻🔍📈🎁🤖]+[\s]*$',
    ]
    
    # 短元数据行模式（作者/编辑/来源行，长度<80才整行跳过）
    metadata_line_pattern = r'^[\s]*\*{0,2}\s*(作者|编辑|来源|出处)\s*[｜|:：]'
    # 纯名字行（如 "Li Yuan Li Yuan"）
    name_line_pattern = r'^[\s]*[A-Za-z]+(\s+[A-Za-z]+)+\s*$'
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 跳过匹配通用噪声模式的行
        if any(re.match(p, line) for p in noise_patterns):
            continue
        # 跳过纯名字行（如 "Li Yuan Li Yuan"）
        if re.match(name_line_pattern, line):
            continue
        # 跳过短的元数据行（纯作者/编辑/来源信息，<80字符），长行保留做行内清洗
        if re.match(metadata_line_pattern, line) and len(line) < 80:
            continue
        cleaned_lines.append(line)
    
    text = '\n'.join(cleaned_lines)
    
    # 去除 markdown 加粗/格式标记
    text = re.sub(r'\*{2,}', '', text)
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)  # 内联图片
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)  # 链接保留文字
    
    # 去除行内残留的作者/编辑标记（如 "作者｜Li Yuan 编辑｜ 郑玄"）
    text = re.sub(r'(作者|编辑|来源|出处)\s*[｜|:：]\s*[\w\s\.]+?(?=\s*(?:作者|编辑|来源|出处)|[，。！？\n]|$)', '', text)
    
    # 压缩连续空白
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    
    return text.strip()


def generate_summary_rule_based(content, title="", max_length=200):
    """基于规则生成文章摘要"""
    if not content:
        return ""
    
    # 先清洗噪声
    content = _clean_content_for_summary(content)
    
    content = re.sub(r'\s+', ' ', content)
    content = re.sub(r'[🦞📝🛠️💡🔥⭐✨✅❌📌🎯📊💪⚡🌟💎🎁❤️👇📌]', '', content)
    
    # 优先从文章开头提取关键信息（通常包含核心观点）
    intro_section = content[:800] if len(content) > 800 else content
    
    # 从文章开头提取关键句子（通常包含核心观点）
    intro_sentences = re.split(r'[。！？\n]', intro_section)
    intro_sentences = [s.strip() for s in intro_sentences if len(s.strip()) > 15 and len(s.strip()) < 200]
    
    # 从全文提取句子
    sentences = re.split(r'[。！？\n]', content)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15 and len(s.strip()) < 200]
    
    # 过滤掉代码、命令行、URL、指令等
    filtered_sentences = []
    skip_patterns = [
        r'^```', r'^python', r'^npm', r'^\$', r'^>', r'^https?://',
        r'^/', r'^\[', r'^\d+\.', r'^[-\*\+#]',  # 过滤 markdown 格式
        r'^(请|建议|注意|提示|警告)',  # 过滤指令性文字
        r'^(作者|编辑|来源)[｜|:：]',  # 过滤残留的作者/编辑标记
    ]
    
    for sent in sentences:
        if any(re.match(p, sent) for p in skip_patterns):
            continue
        # 过滤纯数字或纯符号
        if re.match(r'^[\d\s\W]+$', sent):
            continue
        # 过滤过短的纯人名（如 "Li Yuan"）
        if re.match(r'^[A-Za-z]+(\s[A-Za-z]+)+$', sent) and len(sent) < 30:
            continue
        filtered_sentences.append(sent)
    
    # 关键句识别（优先级排序）
    key_patterns = [
        r'(本文|文章|指出|认为|表示|介绍|分享|讲解|说明|阐述)',
        r'(核心|关键|要点|重点|本质|实质)',
        r'(总结|结论|建议|启示|意义|价值)',
    ]
    
    key_sentences = []
    normal_sentences = []
    
    # 优先使用开头的句子
    for sent in intro_sentences[:8]:
        is_key = any(re.search(pattern, sent) for pattern in key_patterns)
        if is_key:
            key_sentences.append(sent)
        else:
            normal_sentences.append(sent)
    
    # 再从全文中找关键句
    for sent in filtered_sentences[:30]:
        if sent in intro_sentences[:8]:
            continue
        is_key = any(re.search(pattern, sent) for pattern in key_patterns)
        if is_key and len(sent) > 25:
            key_sentences.append(sent)
    
    # 构建摘要
    summary_parts = []
    
    # 优先使用关键句
    if key_sentences:
        summary_parts.extend(key_sentences[:3])
    
    # 补充普通句子直到接近 max_length
    if normal_sentences:
        for sent in normal_sentences[:5]:
            if len(''.join(summary_parts)) + len(sent) < max_length - 5:
                summary_parts.append(sent)
    
    summary = '。'.join(summary_parts)
    summary = re.sub(r'。+', '。', summary)
    summary = summary.strip('。')
    
    summary = _normalize_ending(_truncate_to_sentence(summary, max_length))

    return summary


# ============ NotebookLM 集成 ============

def setup_notebooklm_notebook():
    """确保 NotebookLM 笔记本存在"""
    try:
        # 先确认 notebooklm 命令可用
        check = subprocess.run(
            [NOTEBOOKLM_CMD, '--help'],
            capture_output=True,
            text=True
        )
        if check.returncode != 0:
            print(f"   ⚠️ NotebookLM 命令不可用: {check.stderr.strip()}")
            return False

        # 查找笔记本
        result = subprocess.run(
            [NOTEBOOKLM_CMD, 'list'],
            capture_output=True,
            text=True
        )

        if result.returncode == 0 and NOTEBOOK_NAME in result.stdout:
            print(f"   ✅ NotebookLM 笔记本「{NOTEBOOK_NAME}」已存在")
            return True

        # 创建笔记本
        print(f"   创建 NotebookLM 笔记本「{NOTEBOOK_NAME}」...")
        result = subprocess.run(
            [NOTEBOOKLM_CMD, 'create', NOTEBOOK_NAME],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            print(f"   ✅ 笔记本创建成功")
            return True

        stderr = (result.stderr or '').strip() or (result.stdout or '').strip() or '未知错误'
        print(f"   ⚠️ 笔记本创建失败: {stderr}")
        return False
    except FileNotFoundError:
        print("   ⚠️ NotebookLM 命令未安装，跳过上传")
        return False
    except Exception as e:
        print(f"   ⚠️ NotebookLM 设置失败: {e}")
        return False


import time


# NotebookLM 已停用（2026-11-18）：以下函数不再被主流程调用，保留仅为历史参考。
def upload_to_notebooklm(file_path, title, max_retries=3, retry_delay=3):
    """上传本地 Markdown 文件到 NotebookLM（带自动重试）。

    NotebookLM 对特殊字符文件名兼容性差，上传时自动去除特殊字符保留中文。
    """
    try:
        print(f"   上传到 NotebookLM...")

        # 去除文件名中的特殊字符（保留中文、字母、数字、下划线、连字符、点号）
        import tempfile
        original_path = Path(file_path)
        safe_name = re.sub(r'[^\w\u4e00-\u9fff.\-]', '', original_path.stem) or 'upload'
        tmp_path = Path(tempfile.gettempdir()) / f"{safe_name}.md"
        tmp_path.write_text(original_path.read_text(encoding='utf-8'), encoding='utf-8')

        for attempt in range(1, max_retries + 1):
            result = subprocess.run(
                [NOTEBOOKLM_CMD, 'source', 'add', str(tmp_path), '--title', title, '--notebook', NOTEBOOK_ID],
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode == 0:
                print(f"   ✅ 上传成功，已添加到「{NOTEBOOK_NAME}」笔记本")
                tmp_path.unlink(missing_ok=True)
                return True

            # 判断是否为可重试错误（服务端偶发抖动通常返回空错误信息）
            stderr = result.stderr.strip() if result.stderr else ''
            stdout = result.stdout.strip() if result.stdout else ''
            error_msg = stderr or stdout or '(空错误)'

            if attempt < max_retries:
                wait = retry_delay * attempt  # 递增等待：3s, 6s
                print(f"   ⚠️ 上传失败 (第{attempt}次): {error_msg}")
                print(f"   ⟳ {wait}秒后重试...")
                time.sleep(wait)
            else:
                print(f"   ⚠️ 上传失败 (已重试{max_retries-1}次): {error_msg}")
                tmp_path.unlink(missing_ok=True)
                return False
    except subprocess.TimeoutExpired:
        print(f"   ⚠️ NotebookLM 上传超时（已重试{max_retries-1}次）")
        tmp_path.unlink(missing_ok=True)
        return False
    except Exception as e:
        print(f"   ⚠️ 上传失败: {e}")
        tmp_path.unlink(missing_ok=True)
        return False


# ============ 飞书多维表格推送 ============

# ============ 文章分类 ============

# 飞书多维表格 category 字段的合法选项（select，顺序与表内一致）
CATEGORY_OPTIONS = [
    "AI 算力", "模型技术", "Agent基建", "AI软件工程", "内容创作",
    "个人生产力", "行业应用", "智能终端", "其他", "无匹配类别",
]

CLASSIFY_RUBRIC = """- AI 算力：芯片/GPU/数据中心/算力基础设施与成本
- 模型技术：模型自身的发布、训练、架构、能力评测、技术报告
- Agent基建：Agent 的工程底座与落地方法（框架、协议与工具调用、记忆、主动性、多智能体、安全护栏、技能市场）
- AI软件工程：用 AI 写代码的工程实践（编码工具、研发流程、CI/CD、工程化、研发组织）
- 内容创作：生成图像/视频/音频/文案的创作方法与工具
- 个人生产力：个人效率与知识管理（笔记、搜索、办公、学习、个人自动化）
- 行业应用：某行业/产业的落地或政策（政务、医疗、金融、教育、制造、文化传媒）
- 智能终端：端侧设备（手机、眼镜、耳机、汽车、机器人、具身智能）
- 其他：招聘、活动/沙龙/报名、纯商业融资新闻、与 AI 无关
- 无匹配类别：确实判不准时用它，不要勉强归入上面任何一类"""

def _load_llm_config():
    """读取 skill .env 的主模型配置（与摘要生成同源）。返回 (api_key, base_url, model) 或 None"""
    skill_env_path = Path(__file__).resolve().parent.parent / ".env"
    api_key = ""
    base_url = "https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1"
    model_name = "deepseek-v4.1-flash"
    try:
        if skill_env_path.exists():
            for line in skill_env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                val = val.strip().strip('"').strip("'")
                if key.strip() == "OPENAI_API_KEY":
                    api_key = val
                elif key.strip() == "OPENAI_BASE_URL":
                    base_url = val or base_url
                elif key.strip() == "OPENAI_MODEL":
                    model_name = val or model_name
    except Exception:
        pass
    if not api_key or api_key.startswith("***"):
        return None
    return (api_key, base_url, model_name)


def _match_category(text):
    """把模型输出对齐到合法选项（容忍空格/大小写/多余文字）；长选项优先，避免「其他」误吞"""
    if not text:
        return None
    t_norm = text.strip().strip("\"'`。.,，").replace(" ", "").lower()
    if not t_norm:
        return None
    for opt in sorted(CATEGORY_OPTIONS, key=len, reverse=True):
        if opt.replace(" ", "").lower() in t_norm:
            return opt
    return None


def classify_article_llm(title, summary="", content="", verbose=True):
    """用主模型按「文章主体」判类；返回选项名，判不了/不可用返回 None（交给规则兜底）"""
    cfg = _load_llm_config()
    if not cfg:
        if verbose:
            print("   ⚠️ 主模型未配置，改用关键词规则判类")
        return None

    api_key, base_url, model_name = cfg
    chat_url = base_url.rstrip("/")
    if not chat_url.endswith("/chat/completions"):
        chat_url = chat_url.rstrip("/") + "/chat/completions"

    body = re.sub(r"\s+", " ", (content or "").strip())[:1200]
    options_txt = "\n".join(f"- {o}" for o in CATEGORY_OPTIONS)
    prompt = f"""你是资讯分类员。给下面这篇文章从固定选项里选一个分类。

可选分类（必须原样输出其中之一，不要输出别的字）：
{options_txt}

判定标准（只看「文章主体是什么、想给读者什么」，不要因为文中顺带提到某个词就归到那一类）：
{CLASSIFY_RUBRIC}

标题：{title}
摘要：{summary}
正文开头：{body}

分类："""

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 64,
        "temperature": 0,
    }
    last_err = "未知错误"
    # 推理模型优先关闭 thinking，端点不支持时回退重试
    for extra in ({"enable_thinking": False}, {}):
        try:
            resp = requests.post(
                chat_url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=dict(payload, **extra),
                timeout=45,
            )
        except Exception as e:
            last_err = str(e)[:80]
            continue
        if resp.status_code != 200:
            last_err = f"HTTP {resp.status_code}"
            continue
        try:
            msg = resp.json()["choices"][0]["message"]
            raw = (msg.get("content") or "").strip() or (msg.get("reasoning_content") or "").strip()
        except Exception as e:
            last_err = f"响应解析失败 {str(e)[:60]}"
            continue
        label = _match_category(raw)
        if label:
            return label
        last_err = f"输出无法识别「{raw[:40]}」"

    if verbose:
        print(f"   ⚠️ 主模型判类失败({last_err})，改用关键词规则")
    return None


def classify_article_rules(title, summary=""):
    """加权关键词规则（含 title 加权与分类累加）；不到阈值时返回「无匹配类别」"""
    text = f"{title} {summary}".lower()
    title_lower = title.lower()

    # 非AI内容 → 直接返回"其他"
    non_ai_kw = ["招聘", "诚聘", "招贤", "加入我们", "简历", "直播预告", "预告", "倒计时"]
    if any(kw in title for kw in non_ai_kw):
        return "其他"

    # 加权规则：(分类, [(关键词, 权重)])
    rules = [
        ("AI 算力", [
            ("芯片", 10), ("GPU", 10), ("TPU", 10), ("NPU", 10),
            ("数据中心", 9), ("算力", 9), ("服务器", 8), ("集成电路", 9), ("半导体", 9),
            ("训练成本", 8), ("推理成本", 8), ("算力租赁", 9),
            ("昇腾", 10), ("英伟达", 8), ("NVIDIA", 8),
            ("H100", 9), ("H200", 9), ("B200", 9),
            ("推理芯片", 9), ("专用芯片", 8), ("智算中心", 9), ("液冷", 7),
        ]),
        ("模型技术", [
            ("CVPR", 10), ("ICLR", 10), ("NeurIPS", 10), ("AAAI", 10), ("ICML", 10),
            ("SOTA", 9), ("Benchmark", 9), ("技术报告", 9), ("综述", 9),
            ("微调", 7), ("蒸馏", 7), ("量化", 7), ("推理优化", 7), ("多模态", 7),
            ("Transformer", 7), ("模型架构", 7), ("数据集", 8),
            ("模型发布", 8), ("最强模型", 7), ("新模型", 7),
            ("开源模型", 8), ("评测", 8), ("MoE", 8), ("长上下文", 7),
            ("RLHF", 8), ("GRPO", 8), ("DPO", 8), ("世界模型", 8),
            ("技术路线", 7), ("持续学习", 7),
        ]),
        ("Agent基建", [
            ("MCP", 10), ("Hook", 9), ("沙箱", 8), ("多智能体", 9), ("协议", 7),
            ("AIP", 9), ("Tool Use", 9), ("Function Calling", 9),
            ("Agent框架", 9), ("驾驭层", 10), ("护栏", 9),
            ("Agent三件套", 10), ("安全治理", 8), ("智能体安全", 8), ("技能市场", 8),
            ("记忆", 7), ("工作流", 7),
            ("Sif", 9), ("电商Agent", 8), ("业务监控", 8), ("Skill", 8),
        ]),
        ("AI软件工程", [
            ("Claude Code", 10), ("GitHub Copilot", 10), ("Cursor", 10),
            ("Vibe Coding", 10), ("Vibe Design", 10), ("Codex", 10),
            ("代码生成", 9), ("IDE", 9), ("编程", 8),
            ("代码审查", 8), ("Code Review", 8),
            ("DevOps", 8), ("CI/CD", 8), ("工程化", 8), ("研发效能", 8),
            ("一人公司", 8), ("AI员工", 9), ("软件工程", 8), ("测试", 7), ("运维", 7),
            ("AI Native", 9), ("研发范式", 8), ("核心系统", 7),
            ("AI基础设施", 9), ("研发全链路", 9), ("结果即服务", 8),
        ]),
        ("内容创作", [
            ("Seedance", 10), ("Sora", 9), ("Midjourney", 9), ("Stable Diffusion", 9),
            ("Vidu", 9), ("LibTV", 10),
            ("短剧", 9), ("漫剧", 9), ("游戏创作", 8), ("营销内容", 7),
            ("设计工具", 8), ("AI配音", 9), ("AI音乐", 9), ("3D模型", 8),
            ("视频生成", 8), ("AI视频", 8), ("AI绘画", 8), ("AI写作", 8),
            ("图像生成", 8), ("内容创作", 8), ("内容生产", 8),
        ]),
        ("个人生产力", [
            ("知识库", 9), ("办公", 7), ("学习", 6), ("搜索", 7),
            ("信息处理", 7), ("PPT", 9), ("个人自动化", 8), ("消费级", 7),
            ("效率工具", 8), ("Notion AI", 10), ("办公自动化", 8), ("自动剪辑", 8),
            ("ChatCut", 10), ("WPS", 8), ("灵犀", 8), ("WorkBuddy", 10),
        ]),
        ("行业应用", [
            ("医疗AI", 9), ("金融AI", 9), ("教育AI", 9), ("政务AI", 9),
            ("科学智能", 9), ("AI for Science", 10),
            ("制造", 7), ("零售", 7), ("文化传媒", 7), ("法律AI", 8),
            ("农业", 7), ("制药", 8), ("药物发现", 9), ("精准医疗", 8),
            ("智慧城市", 8), ("智慧教育", 8),
        ]),
        ("智能终端", [
            ("AI手机", 10), ("AI眼镜", 10), ("智能眼镜", 10), ("AI耳机", 10),
            ("可穿戴", 8), ("智能汽车", 9), ("自动驾驶", 9), ("智能家居", 8),
            ("Apple Intelligence", 10), ("AI PC", 9),
            ("AI Pin", 9), ("Rabbit", 9),
            ("端侧", 8), ("具身智能", 8), ("人形机器人", 9), ("智能终端", 9),
            ("机器人", 7),
        ]),
    ]

    best_cat = None
    best_weight = 0
    scores = {}
    for cat, keywords in rules:
        sc = 0
        for kw, weight in keywords:
            k = kw.lower()
            if k in title_lower:
                sc += weight * 3      # 标题命中的信号强度远高于摘要
            elif k in text:
                sc += weight
        if sc:
            scores[cat] = sc
    if scores:
        for cat, sc in scores.items():
            if sc > best_weight:
                best_weight = sc
                best_cat = cat

    if best_cat and best_weight >= 8:
        return best_cat

    # 兜底启发式
    fallback_rules = [
        (["芯片", "GPU", "算力", "服务器", "数据中心"], "AI 算力"),
        (["模型", "算法", "大模型", "评测", "论文", "Benchmark"], "模型技术"),
        (["Agent", "智能体", "MCP", "安全治理", "技能"], "Agent基建"),
        (["编码", "编程", "代码", "开源", "开发框架", "软件工程", "IDE"], "AI软件工程"),
        (["视频", "图像", "绘画", "写作", "创作", "生成", "短剧", "漫剧"], "内容创作"),
        (["知识库", "办公", "笔记", "PPT", "效率"], "个人生产力"),
        (["教育", "医疗", "金融", "政务", "制造", "科学", "法律"], "行业应用"),
        (["手机", "眼镜", "耳机", "终端", "机器人", "汽车", "可穿戴"], "智能终端"),
        (["融资", "投资", "收购", "上市", "观点", "趋势", "思考", "深度", "访谈"], "其他"),
    ]
    for kws, cat in fallback_rules:
        if any(k in text for k in kws):
            return cat

    # 规则也判不出来：按口径返回「无匹配类别」，不硬塞 AI软件工程
    return "无匹配类别"


def classify_article(title, summary="", content=""):
    """文章分类：先排除非AI/活动稿 → 主模型按「文章主体」判类 → 失败用加权规则兜底"""
    text = f"{title} {summary}".lower()

    # 非AI内容 → 直接返回"其他"
    non_ai_kw = ["招聘", "诚聘", "招贤", "加入我们", "简历", "直播预告", "预告", "倒计时"]
    if any(kw in title for kw in non_ai_kw):
        return "其他"

    label = classify_article_llm(title, summary, content)
    if label:
        return label
    return classify_article_rules(title, summary)


def push_to_feishu(url, title, summary, author="", webhook_url=None, category="其他"):
    """推送文章到飞书多维表格（通过 lark-cli）"""
    import subprocess
    
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    record_data = {
        "fields": FEISHU_FIELDS,
        "rows": [[title, url, summary, author, category, now]]
    }
    
    try:
        result = subprocess.run(
            [
                "lark-cli", "base", "+record-batch-create",
                "--base-token", FEISHU_BASE_TOKEN,
                "--table-id", FEISHU_TABLE_ID,
                "--as", "user",
                "--json", json.dumps(record_data, ensure_ascii=False)
            ],
            capture_output=True, text=True, timeout=30
        )
        
        resp = json.loads(result.stdout) if result.stdout else {}
        
        if resp.get("ok") or resp.get("data", {}).get("records"):
            return True, resp
        else:
            error_msg = resp.get("error", {}).get("message", result.stderr or "未知错误")
            return False, {"error": error_msg}
            
    except Exception as e:
        return False, {"error": str(e)}


# ============ devmaster 精选资讯入库 ============

FEATURED_NEWS_API_URL = "https://devmaster.cn/api/featured-news/ingest"


def _skill_env_value(key):
    """读取 news-collect/.env 里的单个变量（环境变量优先）"""
    import os
    val = os.getenv(key)
    if val:
        return val.strip()
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def ingest_to_featured_news(title, url, summary, source="", category="", tool=""):
    """写入 devmaster.cn 精选资讯库（/api/featured-news/ingest），externalId 按 url 哈希生成以保证幂等"""
    import hashlib

    token = _skill_env_value("FEATURED_NEWS_INGEST_TOKEN")
    if not token:
        print("   ⚠️ FEATURED_NEWS_INGEST_TOKEN 未配置，跳过 devmaster 入库")
        return False, {"error": "token missing"}

    external_id = "news-collect:" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    item = {
        "externalId": external_id,
        "title": title,
        "url": url,
        "description": summary,
        "source": source or "",
        "category": category or "",
    }
    if tool:
        item["tool"] = tool

    try:
        resp = requests.post(
            FEATURED_NEWS_API_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            },
            json={"items": [item]},
            timeout=30,
        )
        try:
            result = resp.json()
        except Exception:
            result = {"raw": resp.text[:300]}
        if resp.status_code == 200 and not (isinstance(result, dict) and result.get("error")):
            print(f"   ✅ 已写入 devmaster 精选资讯库（externalId={external_id}）: {json.dumps(result, ensure_ascii=False)[:200]}")
            return True, result
        print(f"   ❌ devmaster 入库失败 HTTP {resp.status_code}: {json.dumps(result, ensure_ascii=False)[:300]}")
        return False, result
    except Exception as e:
        print(f"   ❌ devmaster 入库异常: {e}")
        return False, {"error": str(e)}


# ============ IMA 知识库 ============

def add_to_ima_kb(url):
    """添加文章 URL 到 IMA 知识库（支持公众号、X/Twitter、飞书文档等公网可访问的 URL）"""
    client_id = ""
    api_key = ""
    
    # 从配置文件读取
    id_file = IMA_CONFIG_PATH / "client_id"
    key_file = IMA_CONFIG_PATH / "api_key"
    if id_file.exists():
        client_id = id_file.read_text().strip()
    if key_file.exists():
        api_key = key_file.read_text().strip()
    
    if not client_id or not api_key:
        print("   ⚠️ IMA 认证未配置，跳过")
        return
    
    payload = json.dumps({
        "knowledge_base_id": IMA_KB_ID,
        "urls": [url]
    }).encode('utf-8')
    
    req = urllib.request.Request(
        f"{IMA_API_BASE}/openapi/wiki/v1/import_urls",
        data=payload,
        headers={
            'Content-Type': 'application/json',
            'ima-openapi-clientid': client_id,
            'ima-openapi-apikey': api_key,
        },
        method='POST'
    )
    
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.loads(response.read().decode('utf-8'))
    
    if result.get('code') == 0:
        results = result.get('data', {}).get('results', {})
        if not results:
            print("   ❌ IMA 入库异常：返回 code=0 但没有结果，请人工核对")
        for item in results.values():
            if item.get('ret_code') == 0:
                print("   ✅ 已添加到 IMA「AI资讯」知识库")
            else:
                print(f"   ❌ IMA 入库失败: ret_code={item.get('ret_code')} {item.get('errmsg', '未知错误')}")
    else:
        print(f"   ❌ IMA 入库失败(code={result.get('code')}): {result.get('msg', '未知错误')} —— 需人工补导，ID 与查法见 references/ima-maintenance.md")


# ============ Markdown 生成 ============

def create_markdown_content(title, author, url, summary, content):
    """创建 Markdown 格式内容"""
    markdown = f"# {title}\n\n"
    if author:
        markdown += f"**作者**: {author}\n\n"
    markdown += f"**来源**: {url}\n\n"
    markdown += "---\n\n"
    markdown += "## 摘要\n\n"
    markdown += f"{summary}\n\n"
    markdown += "---\n\n"
    markdown += "## 正文\n\n"
    markdown += content
    return markdown




_FILENAME_MAP = {
    '\\': '＼', '/': '／', ':': '：', '*': '＊', '?': '？',
    '<': '〈', '>': '〉', '|': '｜', '"': '',
}
_WIN_RESERVED = {'CON', 'PRN', 'AUX', 'NUL'} | {f'COM{i}' for i in range(1, 10)} | {f'LPT{i}' for i in range(1, 10)}


def sanitize_filename(text):
    """清理文件名中的非法字符（Windows/macOS 通行的 \\ / : * ? " < > |）。

    可读的符号换成全角等价物（：？｜〈〉），双引号直接删掉（成对出现时
    换成全角反而更难看）；控制字符、首尾空格与结尾句点一并去掉，
    避免在不同系统间拷贝或同步时保存失败。
    """
    text = ''.join(_FILENAME_MAP[ch] if ch in _FILENAME_MAP else ch for ch in text)
    text = re.sub(r'[\x00-\x1f\x7f]+', '', text)
    text = re.sub(r'\s+', '', text).strip(' .')
    if text.upper() in _WIN_RESERVED:
        text = f'_{text}'
    return text


def unique_raw_markdown_path(raw_dir, base_name):
    """避免文件名重复，自动追加序号。"""
    candidate = raw_dir / f"{base_name}.md"
    if not candidate.exists():
        return candidate

    idx = 2
    while True:
        candidate = raw_dir / f"{base_name}_{idx}.md"
        if not candidate.exists():
            return candidate
        idx += 1


def save_raw_markdown(title, markdown_content, output_dir=None):
    """将抓取到的文章 Markdown 存储到指定目录。"""
    if output_dir:
        raw_dir = Path(output_dir).expanduser()
    else:
        raw_dir = Path('~/work/github/media-conent/raw').expanduser()
    raw_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.now().strftime('%Y-%m-%d')
    safe_title = sanitize_filename(title)[:80] or 'article'
    base_name = f"{today}_{safe_title}"
    file_path = unique_raw_markdown_path(raw_dir, base_name)
    file_path.write_text(markdown_content, encoding='utf-8')
    return file_path

# ============ 主流程 ============

def main():
    parser = argparse.ArgumentParser(description='News Collect V2 - 抓取、摘要、入库（NotebookLM 已停用）')
    parser.add_argument('url', help='文章URL')
    parser.add_argument('--no-push', action='store_true', help='不推送到飞书，仅输出结果')
    parser.add_argument('--summary-length', type=int, default=200, help='摘要长度（默认200字）')
    parser.add_argument('--summary-engine', choices=['glm', 'rule'], default='glm', help='摘要引擎：glm(默认) | rule')
    parser.add_argument('--output-dir', help='自定义文章存储目录，支持 ~ 写法。默认: ~/work/github/media-conent/raw')
    
    args = parser.parse_args()
    
    print(f"🚀 开始处理: {args.url}")
    print("="*60)
    
    # 1. 抓取内容
    print("\n[1/5] 抓取内容...")
    data = fetch_article(args.url)
    
    if "error" in data:
        error_msg = data['error']
        print(f"❌ 抓取失败: {error_msg}")
        sys.exit(1)
    
    print(f"✅ 抓取成功: {data['title']}")
    if data['author']:
        print(f"   作者: {data['author']}")
    
    # 2. 生成摘要
    print("\n[2/5] 生成摘要...")
    summary = generate_summary_with_llm(data['content'], data['title'], args.summary_length, engine=args.summary_engine)
    print(f"✅ 摘要生成完成 ({len(summary)}字)")
    
    # 3. 创建 Markdown 并保存到本地
    print("\n[3/5] 创建并保存 Markdown...")
    markdown_content = create_markdown_content(
        data['title'],
        data.get('author', ''),
        args.url,
        summary,
        data['content']
    )
    raw_path = save_raw_markdown(data['title'], markdown_content, args.output_dir)
    print(f"✅ 已保存到: {raw_path}")
    
    # 4. 推送到飞书多维表格
    category = classify_article(data['title'], summary, data.get('content', ''))
    if not args.no_push:
        print("\n[4/6] 推送到飞书多维表格...")
        source_name = data.get('source_name', '')
        print(f"   🏷️  分类: {category}")
        success, response = push_to_feishu(
            args.url,
            data['title'],
            summary,
            source_name,
            category=category
        )
        
        if success:
            print("✅ 推送成功！")
        else:
            print(f"❌ 推送失败: {response.get('error', '未知错误')}")
            sys.exit(1)

        print("\n[5/6] 写入 devmaster 精选资讯库（featured-news）...")
        ingest_to_featured_news(
            data['title'],
            args.url,
            summary,
            source=source_name,
            category=category,
        )
    
    # 6. 添加到 IMA 知识库（排除 X/Twitter，IMA 无法解析其页面）
    if not args.no_push and IMA_KB_ENABLED and not is_twitter_url(args.url):
        print("\n[6/6] 添加到 IMA 知识库...")
        try:
            add_to_ima_kb(args.url)
        except Exception as e:
            print(f"⚠️ IMA 知识库添加失败: {e}")
    
    # 7. 输出结果
    print("\n" + "="*60)
    print("📋 处理结果:")
    print("="*60)
    result = {
        "url": args.url,
        "title": data['title'],
        "author": data.get('author', ''),
        "summary": summary,
        "category": category,
        "raw_markdown_path": str(raw_path)
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    
    print("\n✨ 完成!")


if __name__ == "__main__":
    main()
