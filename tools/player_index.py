# -*- coding: utf-8 -*-
"""
Football Week：選手名検索に使う選手一覧を data/players.json に書き出す。
GitHub Actions で毎晩動かす（.github/workflows/position-averages.yml の中で一緒に実行）。手元でも `python tools/player_index.py` で動く。

・ESPNの選手検索は他の競技の選手が混ざり、所属の情報も古いことがある（例：三笘が「日本U22」）。
  そこで、5大リーグとCL・ELに出ているクラブの登録選手をここでまとめておき、見る人の端末ではこの一覧から探す。
・取れたクラブが少ない時（ESPNの不調など）は書き換えず、前の一覧を残す。
・標準ライブラリだけで動く。
"""
import json, os, sys, time, datetime, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

LEAGUES = ['eng.1', 'esp.1', 'ger.1', 'ita.1', 'fra.1']   # 選手ページで成績を出すリーグ
CUPS = ['uefa.champions', 'uefa.europa']                  # 上に無いクラブだけ足す（所属リーグは開く時に調べるので空にする）
SITE = 'https://site.api.espn.com/apis/site/v2/sports/soccer'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
MIN_PLAYERS = 2000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'players.json')


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if isinstance(e, urllib.error.HTTPError) and e.code == 404:
                return None
            time.sleep(1.5 * (i + 1))
    return None


def main():
    teams = {}   # tid -> [英語名, リーグ]
    src = {}     # tid -> 登録選手を取る大会
    for lg in LEAGUES + CUPS:
        d = get(f'{SITE}/{lg}/teams') or {}
        for t in ((d.get('sports') or [{}])[0].get('leagues') or [{}])[0].get('teams', []):
            tid = t['team']['id']
            if tid not in teams:
                teams[tid] = [t['team']['displayName'], lg if lg in LEAGUES else '']
                src[tid] = lg
    with ThreadPoolExecutor(6) as ex:
        rosters = list(ex.map(lambda tid: get(f'{SITE}/{src[tid]}/teams/{tid}/roster'), src))
    players, seen, missing = [], set(), 0
    for tid, r in zip(src, rosters):
        a = (r or {}).get('athletes') or []
        missing += not a
        for p in a:
            if p.get('displayName') and p['id'] not in seen:
                seen.add(p['id'])
                players.append([p['id'], p['displayName'], tid])
    print(f'teams {len(teams)} (no roster {missing}), players {len(players)}')
    if len(players) < MIN_PLAYERS:
        print('too few players; keep the previous file')
        return
    out = {'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'), 'teams': teams, 'players': players}
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    sys.exit(main())
