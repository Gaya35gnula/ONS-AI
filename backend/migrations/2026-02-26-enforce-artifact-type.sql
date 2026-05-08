ALTER TABLE task_artifacts
ADD CONSTRAINT task_artifacts_type_check
CHECK (
    artifact_type IN (
        'draft',
        'question',
        'approval_request',
        'completion',
        'failure',
        'reasoning_log',
        'employee_request',
        'employee_response'
    )
);
