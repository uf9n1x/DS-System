"""数据库 schema 常量：必要表与一期旧表。"""

REQUIRED_TABLES = {
    'users',
    'user_groups',
    'user_group_members',
    'nodes',
    'node_acl',
    'audit_logs',
    'table_meta',
    'table_fields',
    'attachments',
    'documents',
    'document_versions',
    'access_requests',
    'notifications',
}

LEGACY_TABLES = {'files', 'table_access', 'table_metadata'}
