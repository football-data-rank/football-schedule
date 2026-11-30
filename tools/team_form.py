# -*- coding: utf-8 -*-
"""
Football Week：順位表の「直近5試合」に使う、クラブごとの最近の勝敗を data/team-form.json に書き出す。
GitHub Actions で毎晩動かす（.github/workflows/position-averages.yml の中で一緒に実行）。手元でも `python tools/team_form.py` で動く。

・ESPNの順位表には直近の成績が無く、月ごとの試合結果（1か月約34KB）から数えるしかない。見る人の端末で毎回読むと重いので、
  ここで数えて小さなファイルにしておく。この後に終わった試合は、サイトが日程表のデータから足す。
・試合数も一緒に書く。サイトは順位表の試合数と照らし合わせ、足りない時だけESPNから数え直す。
・取れなかったリーグは、前の内容を残す。
・標準ライブラリだけで動く。
"""
import json, os, sys, time, datetime, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

LEAGUES = ['eng.1', 'esp.1', 'ger.1', 'ita.1', 'fra.1', 'uefa.champions', 'uefa.europa']
SITE = 'https://site.api.espn.com/apis/site/v2/sports/soccer'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
NOT_PLAYED = ('POSTPONED', 'CANCELED', 'ABANDONED', 'SUSPENDED')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'team-form.json')


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None


def months():
    """今季の8月から今月まで（YYYYMM）"""
    now = datetime.datetime.now(datetime.timezone.utc)
    y, m, out = (now.year if now.month >= 8 else now.year - 1), 8, []
    while (y, m) <= (now.year, now.month):
        out.append(f'{y}{m:02d}')
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def league_form(lg):
    with ThreadPoolExecutor(4) as ex:
        pages = list(ex.map(lambda m: get(f'{SITE}/{lg}/scoreboard?dates={m}&limit=300'), months()))
    if any(p is None for p in pages):
        return None   # 1か月でも欠けると試合数が合わなくなる
    events = {e['id']: e for p in pages for e in p.get('events', [])}
    teams = {}
    for e in sorted(events.values(), key=lambda e: e['date']):
        slug = (e.get('season') or {}).get('slug') or ''
        if (lg.startswith('uefa.') and slug != 'league-phase') or (not lg.startswith('uefa.') and 'play' in slug):
            continue   # 順位表に数えない試合（予選・決勝トーナメント・入れ替え戦）
        c = e['competitions'][0]
        t = c['status']['type']
        if not t.get('completed') or any(x in t.get('name', '') for x in NOT_PLAYED):
            continue
        a, b = c['competitors']
        sa, sb = int(a['score']), int(b['score'])
        for me, x, y in ((a, sa, sb), (b, sb, sa)):
            teams.setdefault(str(me['id']), []).append(e['id'] + ('W' if x > y else 'L' if x < y else 'D'))
    return {tid: [len(r), ','.join(r[-5:])] for tid, r in teams.items()}


def main():
    try:
        with open(OUT, encoding='utf-8') as f:
            old = json.load(f).get('leagues', {})
    except Exception:
        old = {}
    out = {}
    for lg in LEAGUES:
        r = league_form(lg)
        print(lg, 'failed; keep the previous one' if r is None else f'{len(r)} teams')
        out[lg] = old.get(lg, {}) if r is None else r
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'leagues': out}, f, separators=(',', ':'))


if __name__ == '__main__':
    sys.exit(main())
