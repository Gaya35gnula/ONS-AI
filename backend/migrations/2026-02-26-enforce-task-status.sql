ALTER TABLE tasks
ADD CONSTRAINT tasks_status_check
CHECK (
    status IN (
        'idle',
        'planning',
        'working',
        'waiting',
        'approval_required',
        'completed',
        'failed'
    )
);
