"""One synthetic class. No production backend or credentials."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from core import accepted_answers, stable_word_id, valid_blank

TAIPEI = timezone(timedelta(hours=8))


def today():
    return datetime.now(TAIPEI).date().isoformat()


def initial():
    return dict(version=1, days={}, words=[
        ['早餐', 'zǎocān', 'breakfast', '我早上七點吃＿＿。', ''],
        ['公車', 'gōngchē', 'bus', '我每天搭＿＿去學校。', ''],
        ['鉛筆', 'qiānbǐ', 'pencil', '他用＿＿寫字。', ''],
    ])


class Store:
    def __init__(self, path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute('create table if not exists demo(id integer primary key, rev text, body text)')
            db.execute('insert or ignore into demo values(1,?,?)',
                       (uuid4().hex, json.dumps(initial())))

    def read(self):
        with sqlite3.connect(self.path) as db:
            rev, body = db.execute('select rev,body from demo where id=1').fetchone()
            return rev, json.loads(body)

    def save(self, rev, state):
        with sqlite3.connect(self.path) as db:
            return db.execute('update demo set rev=?,body=? where id=1 and rev=?',
                              (uuid4().hex, json.dumps(state, ensure_ascii=False), rev)).rowcount == 1


def publish(state, rows):
    if not all(all(row[:4]) and valid_blank(row[3]) for row in rows):
        raise ValueError('請填妥生詞、拼音、翻譯，並在例句中保留一處「＿＿」。')
    if any(len(set(row[i] for row in rows)) != len(rows) for i in (0, 2)):
        raise ValueError('生詞和配對翻譯不可重複。')
    state.update(words=rows, version=state['version'] + 1)


def start(state, day):
    return state['days'].setdefault(day, dict(words=state['words'], version=state['version'],
                                               step=0, events=[]))


def answer(run, raw):
    words = run['words']
    stage, index = divmod(run['step'], len(words))
    if stage >= 3:
        raise ValueError('今天已完成')
    word, _, meaning, _, aliases = words[index]
    target = raw.strip() == word
    correct = (True, raw == meaning, target or raw.strip() in accepted_answers(aliases))[stage]
    if stage:
        key = stable_word_id(word)
        kind = ['字卡', '配對', '填空'][stage]
        events = run['events']
        first = not any(e['生詞ID'] == key and e['活動'] == kind for e in events)
        events.append({'時間': datetime.now(TAIPEI).isoformat(timespec='seconds'),
                       '生詞ID': key, '生詞': word, '活動': kind, '原始作答': raw,
                       '首次': first, '正確': correct, '原目標': target if stage == 2 else None})
    if correct:
        run['step'] += 1
    return correct

class Cloud:
    url = 'https://pznehaenpfadyjdqgpyh.supabase.co/rest/v1/rpc/vocab_demo_sync'

    def __init__(self, config):
        self.config = config

    def request(self, **params):
        import urllib.request as http
        params['capability'] = self.config['capability']
        req = http.Request(self.url, data=json.dumps(params).encode(),
                           headers={'apikey': self.config['publishable'],
                                    'Content-Type': 'application/json'})
        try:
            with http.urlopen(req, timeout=15) as res:
                return json.load(res)
        except (OSError, ValueError):
            raise RuntimeError('Demo storage unavailable') from None

    def read(self):
        result = self.request()
        return result['revision'], result['body'] or initial()

    def save(self, rev, state):
        return self.request(expected=rev, replacement=state) is True
