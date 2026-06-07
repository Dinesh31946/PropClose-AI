-- Progressive profiling: structured fields extracted from chat (budget, timeline, purpose, requirement).
alter table public.leads
    add column if not exists profiling_data jsonb not null default '{}'::jsonb;

comment on column public.leads.profiling_data is
    'JSON snapshot of buyer profiling (e.g. budget, timeline, purpose, requirement).';

create or replace function public.merge_lead_profiling_data(
    p_lead_id uuid,
    p_org_id uuid,
    p_patch jsonb
)
returns jsonb
language plpgsql
as $$
declare
    merged jsonb;
begin
    update public.leads
    set profiling_data = coalesce(profiling_data, '{}'::jsonb) || coalesce(p_patch, '{}'::jsonb)
    where id = p_lead_id
      and org_id = p_org_id
    returning profiling_data into merged;

    return coalesce(merged, '{}'::jsonb);
end;
$$;
