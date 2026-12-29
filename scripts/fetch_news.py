#!/usr/bin/env python3
"""每日抓 Google News RSS；多家媒體同時報導同一起台灣麥當勞爭議時，自動新增事件並重置計時器。

只用標準函式庫。計時起點 = incidents.json 中最新一筆未標記 "rejected" 的事件。
"""

import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / 'incidents.json'
TW = timezone(timedelta(hours=8))
QUERY = ('intitle:麥當勞 (炎上 OR 道歉 OR 致歉 OR 抵制 OR 挨轟 OR 挨批 OR '
         '惹議 OR 爭議 OR 開罰 OR 下架)')

MIN_SOURCES = 3        # 幾家不同媒體報導同一件事才重置；調高 = 更保守
FOLLOW_UP_DAYS = 60    # 這段期間內提到同一事件關鍵字的報導視為後續，不重置
NEWS_CAP = 50

# 標題必須是「公司／店方」道歉、被批、被罰，而不是客人或路人
HIT_RE = re.compile(
    r'(麥當勞|業者|公司|主管|經理|店家|官方)[^，。！？!?／\s]{0,8}'
    r'(道歉|致歉|歉|認疏失|坦承|挨轟|挨批|惹議|炎上|開罰|挨罰|被罰|下架|停賣)'
    r'|(抵制|開罰|炎上)[^，。！？!?／\s]{0,4}麥當勞'
)
# 國外麥當勞，或挨批的其實是客人、其他人的新聞
EXCLUDE_RE = re.compile(
    r'日本|美國|美麥|全美|中國|大陸|陸網|中網|香港|港人|港女|韓國|南韓|荷蘭|德國|英國|法國|澳洲|印度|'
    r'以色列|梵蒂岡|馬來西亞|新加坡|川普|加盟主|加盟商|寶可夢|'
    r'國民黨|民進黨|民眾黨|建中|雄中|一中|高中生|冒稱|網傳|造謠|假的|怒飆|飆罵|咆哮|登門|婚宴'
)
# 涉及性暴力、自殺、未成年：仍可重置，但網站不顯示標題
SENSITIVE_RE = re.compile(r'性侵|性騷|猥褻|侵犯|輕生|自殺|身亡|少女|少年|女童|男童|未成年')
# 轉載平台不算獨立媒體
AGGREGATOR_RE = re.compile(r'yahoo|line|pchome|msn|facebook|threads|youtube|hinet|香港|hk', re.I)
# 判斷「同一件事」時忽略的通用詞
STOP_RE = re.compile(
    r'麥當勞|道歉|致歉|業者|公司|官方|主管|經理|店家|店員|員工|顧客|客人|民眾|網友|女子|男子|'
    r'新聞|快訊|影音|回應|聲明|發聲|惹議|爭議|挨轟|挨批|炎上|開罰|抵制|下架|停賣|衛生局|'
    r'漢堡|速食|餐廳|門市|台灣|生活|社會|曝光|消費者|[^\u4e00-\u9fff]'
)


def fetch(query: str) -> list[dict]:
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode(
        {'q': query, 'hl': 'zh-TW', 'gl': 'TW', 'ceid': 'TW:zh-Hant'})
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as res:
        root = ET.fromstring(res.read())
    items = []
    for el in root.iter('item'):
        source = (el.findtext('source') or '').strip()
        title = (el.findtext('title') or '').strip().removesuffix(f' - {source}')
        if source.lower().startswith('udn'):   # 同一家媒體的不同名稱
            source = '聯合新聞網'
        link, pub = el.findtext('link') or '', el.findtext('pubDate')
        if not (source and pub and link.startswith('https://')):
            continue
        day = parsedate_to_datetime(pub).astimezone(TW).strftime('%Y-%m-%d')
        items.append({'date': day, 'title': title, 'url': link, 'source': source})
    return items


def is_hit(title: str) -> bool:
    return ('麥當勞' in title and bool(HIT_RE.search(title))
            and not EXCLUDE_RE.search(title))


def bigrams(title: str) -> set[str]:
    return {part[i:i + 2] for part in STOP_RE.sub(' ', title).split()
            for i in range(len(part) - 1)}


def detect(items: list[dict], incidents: list[dict]) -> dict | None:
    """回傳新事件；沒有足夠媒體報導同一件事則回傳 None。"""
    def is_follow_up(item: dict) -> bool:
        day = date.fromisoformat(item['date'])
        return any(
            abs((day - date.fromisoformat(inc['date'])).days) <= FOLLOW_UP_DAYS
            and any(k in item['title'] for k in inc.get('keywords', []))
            for inc in incidents)

    latest = max((i['date'] for i in incidents), default='')
    fresh = [i for i in items if i['date'] > latest and is_hit(i['title'])
             and not AGGREGATOR_RE.search(i['source']) and not is_follow_up(i)]

    # ponytail: 用共同的兩字詞判斷「同一件事」；誤併太多時再換成真正的文字相似度
    by_topic = defaultdict(dict)
    for item in sorted(fresh, key=lambda i: i['date']):
        for bg in bigrams(item['title']):
            by_topic[bg].setdefault(item['source'], item)
    if not by_topic:
        return None
    ranked = sorted(by_topic, key=lambda bg: (-len(by_topic[bg]), bg))
    cluster = list(by_topic[ranked[0]].values())
    if len(cluster) < MIN_SOURCES:
        return None

    sensitive = any(SENSITIVE_RE.search(i['title']) for i in cluster)
    return {
        'date': cluster[0]['date'],
        'title': '多家媒體報導台灣麥當勞相關爭議' if sensitive
                 else f"媒體標題：「{cluster[0]['title']}」",
        'desc': f'系統偵測到 {len(cluster)} 家媒體報導同一議題，自動列入。'
                '內容未經人工查證，請以各報導原文及當事人說明為準。',
        'auto': True,
        'keywords': [bg for bg in ranked if len(by_topic[bg]) >= MIN_SOURCES],
        'sources': [{'label': i['source'], 'url': i['url']} for i in cluster[:6]],
    }


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding='utf-8'))
    items = fetch(f'{QUERY} when:3d')   # 抓取失敗就讓 workflow 直接亮紅燈

    incident = detect(items, data['incidents'])
    if incident:
        data['incidents'].insert(0, incident)
        print(f"[reset] {incident['date']} {incident['title']}")

    seen = {n['url'] for n in data['recent_news']}
    new = [i for i in items if i['url'] not in seen and is_hit(i['title'])
           and not SENSITIVE_RE.search(i['title'])
           and not AGGREGATOR_RE.search(i['source'])]
    data['recent_news'] = sorted(new + data['recent_news'],
                                 key=lambda n: n['date'], reverse=True)[:NEWS_CAP]
    data['last_updated'] = datetime.now(TW).isoformat(timespec='seconds')
    DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                         encoding='utf-8')
    print(f'[done] fetched {len(items)}, +{len(new)} news')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
