PRAGMA trusted_schema = OFF;
WITH recent AS (
    SELECT id, row_number() OVER (PARTITION BY lane ORDER BY id DESC) AS position
    FROM queue WHERE NOT active
)
SELECT json_object(
    'generated',unixepoch(),
    'busy',(SELECT count(*) FROM permits WHERE busy),
    'beats',json((SELECT json_group_array(json_object(
        'lane',lane,'updated',updated,'blocked',blocked
    )) FROM heartbeat)),
    'jobs',json((SELECT json_group_array(json_object(
        'lane',lane,'id',id,'number',number,'head',head,'created',created,
        'live',live,'state',state,'reason',coalesce(reason,''),
        'started',coalesce(started,0),'base',coalesce(base,''),
        'candidate',coalesce(candidate,''),'tree',coalesce(tree,''),
        'result',coalesce(result,''),'run',coalesce(run,0),
        'preview',coalesce(preview,''),'previewRun',coalesce(preview_run,0)
    )) FROM (SELECT * FROM queue WHERE active OR id IN (
        SELECT id FROM recent WHERE position<=50
    ) ORDER BY id DESC)))
);
