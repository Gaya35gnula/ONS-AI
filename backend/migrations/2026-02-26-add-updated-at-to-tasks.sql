ALTER TABLE tasks
ADD COLUMN updated_at TIMESTAMP WITH TIME ZONE DEFAULT now();

UPDATE tasks
SET updated_at = created_at
WHERE updated_at IS NULL;

ALTER TABLE tasks
ALTER COLUMN updated_at SET NOT NULL;
