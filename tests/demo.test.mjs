import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PGlite } from '@electric-sql/pglite';
import { pgcrypto } from '@electric-sql/pglite/contrib/pgcrypto';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';

test('sandbox denies direct reads and invalid credentials, rejects stale writes', async t => {
  const db = new PGlite({extensions:{pgcrypto}});
  t.after(()=>db.close());
  await db.exec('create role anon; create role authenticated; create role service_role; create schema extensions; create extension pgcrypto schema extensions;');
  await db.exec(await readFile('supabase/migrations/202612260001_demo.sql','utf8'));
  const key = randomUUID();
  await db.query("insert into vocab_demo.workspace(key_digest) values(extensions.digest($1::text,'sha256'))",[key]);
  await db.exec('set role anon');
  await assert.rejects(db.query('select * from vocab_demo.workspace'),/permission denied/);
  await assert.rejects(db.query("select public.vocab_demo_sync('')"));
  const {rows:[{rev}]}=await db.query("select public.vocab_demo_sync($1)->>'revision' rev",[key]);
  for (const expected of [true,false]){
    const result=await db.query("select public.vocab_demo_sync($1,$2,'{}') ok",[key,rev]);
    assert.equal(result.rows[0].ok,expected);
  }
});
