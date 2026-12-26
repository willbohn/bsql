# Daily events for a project.dataset.table
SELECT
    `analytics-prod.events.daily`.`user_id`,
    'plain',
    "also a string",
    r'raw\nstring',
    R"RAW",
    b'bytes',
    rb'rawbytes',
    '''triple
quoted''',
    """dq
triple"""
FROM `analytics-prod.events.daily`
WHERE event_date = @event_date
  AND user_id = @user_id;

-- Standard SQL comment
SELECT COUNT(*) AS n
FROM `analytics-prod.events.daily`;
