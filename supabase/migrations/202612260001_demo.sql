begin;
create schema vocab_demo;
revoke all on schema vocab_demo from public, anon, authenticated, service_role;
create table vocab_demo.workspace (
  singleton boolean primary key default true check(singleton),
  key_digest bytea not null,
  revision uuid not null default gen_random_uuid(),
  body jsonb
);
alter table vocab_demo.workspace enable row level security;
revoke all on vocab_demo.workspace from public, anon, authenticated, service_role;

-- Only the isolated Streamlit server knows the random demo capability.
create function public.vocab_demo_sync(capability text, expected uuid default null,
                                       replacement jsonb default null)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  item vocab_demo.workspace;
begin
  select * into item from vocab_demo.workspace
  where key_digest = extensions.digest(capability, 'sha256');
  if not found then raise insufficient_privilege; end if;
  if replacement is null then
    return jsonb_build_object('revision',item.revision,'body',item.body);
  end if;
  if jsonb_typeof(replacement) <> 'object' or octet_length(replacement::text)>4000000 then
    raise exception 'Invalid demo snapshot';
  end if;
  update vocab_demo.workspace set body=replacement,revision=gen_random_uuid()
    where revision=expected;
  return to_jsonb(found);
end $$;
revoke all on function public.vocab_demo_sync(text,uuid,jsonb) from public, authenticated, service_role;
grant execute on function public.vocab_demo_sync(text,uuid,jsonb) to anon;
commit;
