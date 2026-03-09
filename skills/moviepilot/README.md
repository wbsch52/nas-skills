# MoviePilot Skill

`moviepilot` 是一个面向 NAS 场景的技能，基于 MoviePilot API 实现“搜索影视资源 → 选择条目 → 发起下载”的标准化流程。

## 目录结构

- `SKILL.md`：技能触发规则、对话约定与执行流程说明。
- `scripts/moviepilot_api.py`：命令行工具，负责调用 MoviePilot API 完成搜索和下载。

## 功能概览

- 按关键词搜索影视资源（支持分页、站点过滤、结果数量限制）。
- 自动提取并返回更友好的展示字段（标题、站点、大小、做种、发布时间、链接、图片）。
- 将完整搜索结果缓存到本地，支持后续按编号下载。
- 支持通过 `token` 认证，或在无 `token` 时使用账号密码自动登录并缓存 token。

## 运行环境

- Python 3.8+
- 可访问 MoviePilot 服务地址

## 配置方式

优先使用环境变量（也可通过命令行参数覆盖部分配置）：

- `MOVIEPILOT_BASE_URL`：MoviePilot 地址，例如 `http://<ip>:3001`
- `MOVIEPILOT_TOKEN`：Bearer Token（推荐）
- `MOVIEPILOT_USERNAME` / `MOVIEPILOT_PASSWORD`：无 token 时用于自动登录
- `MOVIEPILOT_OTP_PASSWORD`：可选，开启 OTP 时使用

> 若未提供 `MOVIEPILOT_TOKEN`，脚本会尝试使用账号密码登录并把 token 缓存到 `.cache/moviepilot_token.json`。

## 快速开始

在当前目录执行：

```bash
# 1) 搜索资源
python3 scripts/moviepilot_api.py search "星际穿越" --limit 10

# 2) 从最近一次搜索结果中选择编号下载
python3 scripts/moviepilot_api.py download --index 1
```

## 命令说明

### 1) 搜索

```bash
python3 scripts/moviepilot_api.py search "<关键词>" [--page 0] [--sites 站点1,站点2] [--limit 10]
```

- 输出：JSON 格式的资源摘要列表（带 `index` 编号）。
- 缓存：完整原始结果保存到 `.cache/moviepilot_last_search.json`。

### 2) 下载

```bash
python3 scripts/moviepilot_api.py download --index <编号> [--from <结果文件>] [--downloader <下载器名>] [--save-path <路径>]
```

- `--index`：必填，基于搜索结果的 1 开始编号。
- `--from`：可选，自定义搜索结果文件；默认使用 `.cache/moviepilot_last_search.json`。
- `--downloader` / `--save-path`：可选，覆盖下载器与保存路径。

## 常见问题

- 报错“缺少 MOVIEPILOT_BASE_URL”：请先配置 `MOVIEPILOT_BASE_URL` 或使用 `--base-url`。
- 报错“缺少 token”：请配置 `MOVIEPILOT_TOKEN`，或配置账号密码用于自动登录。
- 报错“未找到搜索结果文件”：需要先执行 `search`，或通过 `--from` 指定有效结果文件。
- 报错“编号越界”：下载编号超出可选范围，请按搜索返回的 `index` 选择。
