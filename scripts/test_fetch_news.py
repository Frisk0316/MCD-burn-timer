"""偵測規則自我檢查，標題取自真實報導。執行：python scripts/test_fetch_news.py"""

import json

from fetch_news import DATA_PATH, detect, is_hit

MEDIA = ['中央社', '三立新聞', 'TVBS新聞', 'ETtoday新聞雲', '自由時報']


def items(day, *titles, sources=MEDIA):
    return [{'date': day, 'title': t, 'source': s, 'url': f'https://example.com/{s}'}
            for t, s in zip(titles, sources)]


RAW_BEEF = ('麥當勞吃到「生牛肉堡」慘掛急診！業者反應挨轟 急道歉發聲',
            '吃到生牛肉堡掛急診僅賠4千 麥當勞發聲明致歉',
            '吃到麥當勞「生牛肉堡」！上吐下瀉只賠4千 業者道歉：加強管理訓練')

# 三家媒體報導同一件事 → 重置，日期取最早一篇
hit = detect(items('2026-10-28', *RAW_BEEF), [])
assert hit and hit['date'] == '2026-10-28' and hit['auto'] and len(hit['sources']) == 3

# 只有兩家，或都是轉載平台 → 不重置
assert detect(items('2026-10-28', *RAW_BEEF[:2]), []) is None
assert detect(items('2026-10-28', *RAW_BEEF,
                    sources=['Yahoo新聞', 'LINE TODAY', 'PChome']), []) is None

# 三家各講各的 → 不重置
assert detect(items('2026-10-28', RAW_BEEF[0],
                    '麥當勞「杯蓋變紙封膜」挨批整人 業者解釋了',
                    '中和麥當勞爆夾完整蛋殼 業者認疏失'), []) is None

# 同一事件的後續報導 → 不重置
old = {'date': '2026-10-28', 'keywords': ['生牛肉']}
assert detect(items('2026-11-05', *RAW_BEEF), [old]) is None

# 涉及性暴力等敏感議題 → 可重置，但標題不得外露
sensitive = detect(items('2024-12-27', *['麥當勞為性侵案道歉：認了不夠周延'] * 3), [])
assert sensitive and '性侵' not in sensitive['title'] + sensitive['desc']

# 國外、客人、其他人的新聞 → 不算
for title in ('日本麥當勞爆「寶可夢卡之亂」！官方道歉了',
              '轟美麥當勞「McRib」名字耍花招 公司挨批',
              '怒飆麥當勞店員遭炎上 彰化婦帶星巴克蛋捲登門道歉',
              '國民黨大侵權？拿麥當勞「奶昔大哥」宣傳入黨挨轟 黨內幹部道歉了',
              '建中生揪團吃麥當勞遭炎上 校方道歉',
              '麥當勞買一送一！大薯優惠快收'):
    assert not is_hit(title), title

# 資料檔：每筆都要有日期、摘要與至少兩個 https 來源
for inc in json.loads(DATA_PATH.read_text(encoding='utf-8'))['incidents']:
    assert len(inc['date']) == 10 and inc['title'] and inc['desc'], inc
    assert len(inc['sources']) >= 2, inc['title']
    assert all(s['url'].startswith('https://') for s in inc['sources']), inc['title']

print('OK')
