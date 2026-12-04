"""权限矩阵探针脚本的静态校验。"""

from backend.scripts import permission_matrix_probe as probe


def test_probe_covers_every_api_route():
    """探针必须覆盖除兜底路由外的全部 API 路由。"""
    from backend.app import create_app

    app = create_app({'TESTING': True})
    expected = {
        (rule.endpoint, method)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith('/api/') and rule.endpoint != 'api_not_found'
        for method in rule.methods
        if method not in ('HEAD', 'OPTIONS')
    }
    covered = {
        (endpoint, method)
        for endpoint, method, _ in (
            (entry[0], entry[1], entry[2]) for entry in probe.ENDPOINTS
        )
    }
    endpoint_map = {
        'auth.health': 'auth.health_check',
        'auth.me': 'auth.get_current_user_info',
        'auth.login': 'auth.login',
        'auth.logout': 'auth.logout',
        'auth.register': 'auth.register',
        'auth.change-password': 'auth.change_password',
        'admin.users.get': 'admin_users.list_users',
        'admin.users.post': 'admin_users.create_user',
        'admin.users.put': 'admin_users.update_user',
        'admin.groups.get': 'admin_groups.get_groups',
        'admin.groups.post': 'admin_groups.post_group',
        'admin.groups.put': 'admin_groups.put_group',
        'admin.groups.delete': 'admin_groups.remove_group',
        'admin.backup.get': 'admin_backup.get_backups',
        'admin.backup.post': 'admin_backup.trigger_backup',
        'admin.audit': 'audit.list_audit_logs',
        'admin.access.list': 'access_requests.pending_requests',
        'admin.access.review': 'access_requests.review',
        'access.request.mine': 'access_requests.my_requests',
        'access.request.create': 'access_requests.create_request',
        'nodes.tree': 'nodes.tree',
        'nodes.restricted': 'nodes.list_restricted',
        'nodes.get': 'nodes.node_detail',
        'nodes.get.hidden': 'nodes.node_detail',
        'nodes.children': 'nodes.node_children',
        'nodes.children.hidden': 'nodes.node_children',
        'nodes.post': 'nodes.create_node_endpoint',
        'nodes.put': 'nodes.update_node_endpoint',
        'nodes.delete': 'nodes.delete_node_endpoint',
        'nodes.acl.get': 'nodes.list_acl',
        'nodes.acl.post': 'nodes.grant_acl',
        'nodes.acl.delete': 'nodes.revoke_acl',
        'nodes.acl.panel': 'nodes.acl_panel_endpoint',
        'nodes.acl.explain': 'nodes.explain_node_permission',
        'nodes.acl.principals': 'nodes.acl_principals_endpoint',
        'tables.get': 'tables.table_detail',
        'tables.create': 'tables.create_table_endpoint',
        'tables.put': 'tables.update_table_endpoint',
        'tables.delete': 'tables.delete_table_endpoint',
        'tables.import': 'tables.import_table_endpoint',
        'rows.list': 'tables.list_rows_endpoint',
        'rows.create': 'tables.create_row_endpoint',
        'rows.update': 'tables.update_row_endpoint',
        'rows.delete': 'tables.delete_row_endpoint',
        'rows.import': 'tables.import_rows_endpoint',
        'tables.export': 'tables.export_endpoint',
        'attachments.list': 'tables.list_attachments_endpoint',
        'attachments.upload': 'tables.upload_attachment_endpoint',
        'attachments.delete': 'tables.delete_attachment_endpoint',
        'attachments.download': 'tables.download_attachment_endpoint',
        'doc.get': 'documents.document_detail',
        'doc.create': 'documents.create_document_endpoint',
        'doc.put': 'documents.update_document',
        'doc.delete': 'documents.delete_document',
        'doc.content.put': 'documents.save_content',
        'doc.version.post': 'documents.upload_version',
        'doc.download': 'documents.download_version',
        'doc.preview': 'documents.preview_version',
        'doc.rollback': 'documents.rollback_version',
        'search': 'search.search',
        'search.hidden': 'search.search',
        'notifications.get': 'notifications.get_notifications',
        'notifications.read': 'notifications.read_notification',
        'notifications.read_all': 'notifications.read_all',
        'recycle.list': 'recycle_bin.list_batches',
        'recycle.restore': 'recycle_bin.restore',
        'recycle.purge': 'recycle_bin.purge',
    }
    covered_endpoints = {
        (endpoint_map[name], method) for name, method in covered
    }
    missing = expected - covered_endpoints

    assert not missing, f'未覆盖路由：{sorted(missing)}'


def test_probe_uses_eight_roles_and_isolated_databases():
    """探针固定 8 角色，且库名与业务库隔离。"""
    assert [role for role, _ in probe.ROLES] == [
        'admin', 'mgr', 'ed', 'ro', 'none', 'hidden', 'pending', 'disabled',
    ]
    assert probe.SYSTEM_DB != 'ds_system'
    assert probe.DATA_DB != 'ds_data'
