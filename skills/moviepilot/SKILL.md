---
name: moviepilot
description: 使用 MoviePilot API 完成影视资源搜索与下载。只要用户提到 MoviePilot、搜片、找资源、下载某个种子/剧集/电影、"帮我下这个"、"在NAS里用MoviePilot"，就应优先触发本技能并按流程执行。
metadata:
  author: Simon
  version: "1.0"
---

# MoviePilot Skill

用于把「搜资源」和「下资源」变成稳定流程。

## 适用场景
- 用户让你搜索某个影视名称并返回候选资源。
- 用户让你从候选里选定一条并发起下载。
- 用户提到 MoviePilot / NAS 下载 / 站点资源检索。

## 需要的配置（首次）
优先读取环境变量：
- `MOVIEPILOT_BASE_URL`（例如 `http://<moviepilot_ip>:3001` 或你的实际地址）
- `MOVIEPILOT_TOKEN`（可选）
- `MOVIEPILOT_USERNAME` / `MOVIEPILOT_PASSWORD`（当没有 token 时用于自动登录）

如果以上都缺失，先向用户要最少必要信息（base_url + token 或账号密码）。

## 执行步骤

### 1) 搜索资源
运行：
```bash
python3 skills/moviepilot/scripts/moviepilot_api.py search "<关键词>" --limit 10
```

默认会把完整搜索结果缓存到：
- `.cache/moviepilot_last_search.json`

回复用户时：
- 给出编号列表（1,2,3...）
- 每条包含：中文优先标题（优先 subtitle）、站点、大小、做种数、发布时间、资源站点链接 page_url、图片链接（若有）
- 问用户要下载哪一条（编号）

### 2) 发起下载
用户指定编号后运行：
```bash
python3 skills/moviepilot/scripts/moviepilot_api.py download --index <编号>
```

可选参数：
- `--downloader <下载器名>`
- `--save-path <保存路径>`
- `--from <搜索结果文件>`（默认 `.cache/moviepilot_last_search.json`）

### 3) 返回结果
- 成功：告诉用户已提交下载，并回显关键字段（任务标题、下载器、保存路径）。
- 失败：返回 API 错误摘要，并给出下一步建议（比如 token 失效、编号越界、关键词过泛）。

## 对话约定
- 用户只说“下载第3个”时，默认使用最近一次搜索缓存。
- 若当前无缓存或缓存为空，先提醒“需要先搜索”。
- 若用户说“换站点搜”，可在搜索时附加 `--sites`（逗号分隔）。

## 安全
- 不在聊天中回显明文密码。
- token 仅用于 API 调用，不主动外发。
