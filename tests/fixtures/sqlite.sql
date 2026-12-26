-- SQLite catalog sample
SELECT
    "user".id,
    `user`.name,
    [user].email
FROM "user"
WHERE "user".id = ?
  AND `user`.status = ?1
  AND [user].org_id = :org
  AND `user`.team = @team
  AND [user].role = $role;

INSERT INTO blobs (id, payload) VALUES (1, X'0A0B0C');
SELECT x'ff00', 'it''s sqlite';
