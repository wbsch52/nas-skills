#!/usr/bin/env python3
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

CACHE_DIR = Path('.cache')
LAST_SEARCH = CACHE_DIR / 'moviepilot_last_search.json'
TOKEN_FILE = CACHE_DIR / 'moviepilot_token.json'


def eprint(*args):
    print(*args, file=sys.stderr)


def base_url(args):
    u = args.base_url or os.getenv('MOVIEPILOT_BASE_URL', '').strip()
    if not u:
        raise RuntimeError('缺少 MOVIEPILOT_BASE_URL（或 --base-url）')
    return u.rstrip('/')


def http_json(url, method='GET', headers=None, data=None):
    req = urllib.request.Request(url, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    if data is not None:
        if isinstance(data, str):
            data = data.encode('utf-8')
        req.data = data
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode('utf-8')
            if not raw.strip():
                return {}
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')
        raise RuntimeError(f'HTTP {e.code}: {body[:500]}')


def get_token(args):
    env_token = (args.token or os.getenv('MOVIEPILOT_TOKEN', '')).strip()
    if env_token:
        return env_token

    if TOKEN_FILE.exists():
        try:
            tok = json.loads(TOKEN_FILE.read_text()).get('access_token', '').strip()
            if tok:
                return tok
        except Exception:
            pass

    username = os.getenv('MOVIEPILOT_USERNAME', '').strip()
    password = os.getenv('MOVIEPILOT_PASSWORD', '').strip()
    if not (username and password):
        raise RuntimeError('缺少 token，且未提供 MOVIEPILOT_USERNAME/MOVIEPILOT_PASSWORD 用于自动登录')

    b = base_url(args)
    form = {
        'username': username,
        'password': password,
        'grant_type': 'password',
    }
    otp = os.getenv('MOVIEPILOT_OTP_PASSWORD', '').strip()
    if otp:
        form['otp_password'] = otp
    data = urllib.parse.urlencode(form).encode('utf-8')
    res = http_json(
        f'{b}/api/v1/login/access-token',
        method='POST',
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        data=data,
    )
    token = res.get('access_token', '').strip()
    if not token:
        raise RuntimeError('登录成功但未拿到 access_token')
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({'access_token': token}, ensure_ascii=False, indent=2))
    return token


def auth_headers(args):
    t = get_token(args)
    return {'Authorization': f'Bearer {t}'}


def human_size(v):
    try:
        n = float(v)
    except Exception:
        return ''
    gb = n / (1024 ** 3)
    if gb >= 1:
        return f'{gb:.2f} GB'
    mb = n / (1024 ** 2)
    return f'{mb:.1f} MB'


def pick_image_url(item):
    if not isinstance(item, dict):
        return None
    m = item.get('media_info') or {}
    for k in ('poster_path', 'backdrop_path'):
        v = m.get(k)
        if isinstance(v, str) and v.strip():
            if v.startswith('/'):
                return f'https://image.tmdb.org/t/p/w500{v}'
            return v
    t = item.get('torrent_info') or {}
    for k in ('poster', 'image', 'cover'):
        v = t.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return None


def pick_preferred_title(item):
    if not isinstance(item, dict):
        return None
    t = item.get('torrent_info') or {}
    m = item.get('meta_info') or {}
    subtitle = t.get('description') or m.get('subtitle')
    if isinstance(subtitle, str) and subtitle.strip():
        return subtitle.strip()
    return t.get('title') or m.get('title')


def cmd_search(args):
    b = base_url(args)
    qs = {'keyword': args.keyword, 'page': args.page}
    if args.sites:
        qs['sites'] = args.sites
    url = f"{b}/api/v1/search/title?{urllib.parse.urlencode(qs)}"
    data = http_json(url, headers=auth_headers(args))

    # data expected list-like
    if isinstance(data, dict):
        # some servers may wrap in {"data": [...]} 
        results = data.get('data') if isinstance(data.get('data'), list) else data.get('results', [])
    else:
        results = data
    if not isinstance(results, list):
        results = []

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LAST_SEARCH.write_text(json.dumps(results, ensure_ascii=False, indent=2))

    out = []
    for i, r in enumerate(results[: args.limit], start=1):
        # MoviePilot search/title usually returns wrapped objects:
        # { meta_info, torrent_info, media_info }
        t = r.get('torrent_info') if isinstance(r, dict) else None
        m = r.get('meta_info') if isinstance(r, dict) else None
        src = t if isinstance(t, dict) else (r if isinstance(r, dict) else {})
        out.append({
            'index': i,
            'preferred_title': pick_preferred_title(r),
            'title': src.get('title') or (m or {}).get('title'),
            'subtitle': src.get('description') or (m or {}).get('subtitle'),
            'site_name': src.get('site_name') or src.get('site'),
            'size': human_size(src.get('size')),
            'seeders': src.get('seeders'),
            'pubdate': src.get('pubdate'),
            'enclosure': src.get('enclosure'),
            'page_url': src.get('page_url'),
            'image_url': pick_image_url(r),
        })

    print(json.dumps({'count': len(results), 'showing': len(out), 'results': out}, ensure_ascii=False, indent=2))


def cmd_download(args):
    src = Path(args.from_file or LAST_SEARCH)
    if not src.exists():
        raise RuntimeError(f'未找到搜索结果文件: {src}，请先执行 search')
    data = json.loads(src.read_text())
    if not isinstance(data, list) or not data:
        raise RuntimeError('搜索结果为空，请先重新 search')

    idx = args.index - 1
    if idx < 0 or idx >= len(data):
        raise RuntimeError(f'编号越界: {args.index}，可选范围 1-{len(data)}')

    item = data[idx]
    torrent = item.get('torrent_info') if isinstance(item, dict) else None
    if not isinstance(torrent, dict):
        torrent = item
    payload = {'torrent_in': torrent}
    if args.downloader:
        payload['downloader'] = args.downloader
    if args.save_path:
        payload['save_path'] = args.save_path

    b = base_url(args)
    res = http_json(
        f'{b}/api/v1/download/add',
        method='POST',
        headers={**auth_headers(args), 'Content-Type': 'application/json'},
        data=json.dumps(payload, ensure_ascii=False),
    )
    print(json.dumps({'selected_index': args.index, 'selected_title': torrent.get('title'), 'response': res}, ensure_ascii=False, indent=2))


def build_parser():
    p = argparse.ArgumentParser(description='MoviePilot API helper')
    p.add_argument('--base-url', help='MoviePilot base url, e.g. http://nas:3001')
    p.add_argument('--token', help='MoviePilot bearer token (optional)')
    sub = p.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('search', help='search resources by title')
    s.add_argument('keyword')
    s.add_argument('--page', type=int, default=0)
    s.add_argument('--sites', help='comma-separated site ids/names depending on server behavior')
    s.add_argument('--limit', type=int, default=10)
    s.set_defaults(func=cmd_search)

    d = sub.add_parser('download', help='download from cached search result')
    d.add_argument('--index', type=int, required=True, help='1-based index from search results')
    d.add_argument('--from', dest='from_file', help='search result json file path')
    d.add_argument('--downloader', help='downloader name')
    d.add_argument('--save-path', help='save path')
    d.set_defaults(func=cmd_download)
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except Exception as e:
        eprint(f'ERROR: {e}')
        sys.exit(1)


if __name__ == '__main__':
    main()
