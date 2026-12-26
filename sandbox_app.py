"""Standalone test app. Never import the teacher administration entry point."""
import hmac
import os
import streamlit as st
from sandbox_store import Store, Cloud, answer, publish, start, today

st.set_page_config(page_title='華語練習室｜測試模式', page_icon='📚')
st.caption('VOCAB RESEARCH　/　雲端測試模式')
st.title('華語練習室')
st.info('共用測試區 • 僅限模擬資料，請勿輸入個資或正式教材。')
s = st.session_state
cfg = st.secrets['demo']
if 'role' not in s:
    with st.form('login', clear_on_submit=True):
        name = st.text_input('帳號', max_chars=32)
        password = st.text_input('密碼', type='password', max_chars=64)
        if st.form_submit_button('登入', type='primary'):
            for role in ('teacher', 'student'):
                if name and name == cfg[role] and hmac.compare_digest(
                        password.encode(), cfg[role + '_password'].encode()):
                    s.role = role
                    st.rerun()
            st.error('帳號或密碼錯誤')
    st.stop()

if st.button('登出'):
    s.clear()
    st.rerun()

local = os.getenv('VOCAB_SANDBOX_TEST_DB')
store = Store(local) if local else Cloud(cfg)
stamp = today()
try:
    revision, data = store.read()
except RuntimeError:
    st.error('測試服務暫時無法連線，請稍後重新整理。')
    st.stop()


def commit(expected, message=''):
    try:
        if today() != stamp or not store.save(expected, data):
            message = '資料已更新，請確認最新進度。'
    except RuntimeError:
        message = '未收到儲存確認，請重新整理查看最新進度。'
    s.notice = message
    st.rerun()


run = data['days'].get(stamp)
st.caption(f'臺灣日期　{stamp}　·　第 1 課　日常生活')
if s.get('notice'):
    st.info(s.pop('notice'))

if s.role == 'teacher':
    st.subheader('教師 • 練習紀錄')
    st.button('重新整理')
    for date, record in sorted(data['days'].items(), reverse=True):
        logs = record['events']
        done = record['step'] == len(record['words']) * 3
        st.text(f"{date}  {cfg['student']}  v{record['version']}  "
                f"{'已完成' if done else '進行中'}  錯誤 {sum(not x['正確'] for x in logs)} 次")
        if logs:
            st.dataframe(logs, hide_index=True)
    if not run:
        st.caption('今天還沒有練習紀錄。')
    elif st.button('重設今日測試練習', key='reset'+revision):
        del data['days'][stamp]
        commit(revision, '已重設今日練習，學生可重新開始。')
    st.subheader('編輯測試教材')
    st.caption('每題保留一處 ＿＿，備選答案以逗號分隔。已開始的練習沿用原版本。')
    with st.form('edit'+str(data['version'])):
        rows = []
        for i, row in enumerate(data['words']):
            with st.expander(f'{i+1}　{row[0]}'):
                rows.append([st.text_input(label, value, max_chars=100,
                                           key=f"{data['version']}-{i}-{j}").strip()
                             for j, (label, value) in enumerate(zip(
                                 ['生詞','拼音','英文','例句','其他可接受答案'], row))])
        if st.form_submit_button('發布測試教材', type='primary'):
            try:
                publish(data, rows)
            except ValueError as exc:
                st.error(str(exc))
            else:
                commit(revision, '測試教材已更新。')
    st.stop()

st.subheader('學生 • 每日練習')
if not run:
    if st.button('開始練習', type='primary', key='start'+revision):
        start(data, stamp)
        commit(revision)
    st.stop()

words = run['words']
stage, pos = divmod(run['step'], len(words))
st.progress(run['step'] / (3 * len(words)))
if stage == 3:
    st.success('今天已完成，明天再來練習！')
    st.stop()
word, pinyin, meaning, prompt, _ = words[pos]
st.caption(f"{['字卡','配對','填空'][stage]}　{pos+1} / {len(words)}　·　v{run['version']}")
st.text(prompt if stage == 2 else word)
raw = None
if stage == 0:
    st.text(pinyin + '　·　' + meaning)
    if st.button('下一張' if pos+1<len(words) else '開始配對', key='card'+revision):
        raw = ''
elif stage == 1:
    for choice in sorted(row[2] for row in words):
        if st.button(choice, key='match'+revision+choice):
            raw = choice
else:
    with st.form('answer'+revision, clear_on_submit=True):
        value = st.text_input('填入生詞', max_chars=100)
        if st.form_submit_button('送出') and value.strip():
            raw = value
if raw is not None:
    commit(revision, '' if answer(run, raw) else '再試一次，答對就能繼續。')
