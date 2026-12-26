import {chromium} from 'playwright-core';
import {spawn,execFileSync} from 'node:child_process';
import {randomUUID} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {test} from 'node:test';
import {setTimeout as delay} from 'node:timers/promises';

test('two browsers share a sandbox lesson and can reset today',async t=>{
  const env={...process.env};
  if(process.argv[2]!=='--cloud') env.VOCAB_SANDBOX_TEST_DB=join(tmpdir(),randomUUID()+'.sqlite');
  const cfg=JSON.parse(execFileSync('python',['-c',"import toml,json; d=toml.load('.streamlit/secrets.toml')['demo']; print(json.dumps({k:d[k] for k in ['teacher','student','teacher_password','student_password']}))"]));
  const url='http://127.0.0.1:18539';
  const server=spawn('python',['-m','streamlit','run','sandbox_app.py','--server.headless=true','--server.port=18539','--server.address=127.0.0.1'],{env,stdio:'ignore'});
  t.after(()=>server.kill());
  for(let i=0;i<40;i++){
    if(server.exitCode!==null) throw Error('server failed');
    if(await fetch(url).catch(()=>null))break;
    await delay(250);
  }
  const browser=await chromium.launch({channel:'chrome'});
  t.after(()=>browser.close());
  const click=async(p,name)=>p.getByRole('button',{name,exact:true}).click({timeout:12000});
  const show=async(p,text)=>p.getByText(text,{exact:false}).first().waitFor({timeout:12000});
  async function login(role){
    const p=await browser.newPage();
    await p.goto(url);
    await p.getByLabel('帳號',{exact:true}).fill(cfg[role]);
    await p.getByLabel('密碼',{exact:true}).fill(cfg[role+'_password']);
    await click(p,'登入');
    return p;
  }
  const teacher=await login('teacher');
  await show(teacher,'今天還沒有練習紀錄');
  const p=await login('student');
  await click(p,'開始練習');
  for(const [word,next] of [['早餐','下一張'],['公車','下一張'],['鉛筆','開始配對']]){
    await show(p,word);
    await click(p,next);
  }
  for(const [word,meaning] of [['早餐','breakfast'],['公車','bus'],['鉛筆','pencil']]){
    await show(p,word);
    await click(p,meaning);
  }
  for(const [prompt,word] of [['七點','錯'],['七點','早餐'],['去學校','公車'],['寫字','鉛筆']]){
    await show(p,prompt);
    await p.getByLabel('填入生詞').fill(word);
    await click(p,'送出');
    if(word==='錯')await show(p,'再試一次');
  }
  await show(p,'今天已完成');
  await show(await login('student'),'今天已完成');
  await click(teacher,'重新整理');
  await show(teacher,'錯誤 1 次');
  await click(teacher,'重設今日測試練習');
  await show(teacher,'已重設今日練習');
});
