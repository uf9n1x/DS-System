"""上传/备份目录按运行时配置取值（P11-003 / P11-004）。"""

import os

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.utils.db import build_mysql_uri
from backend.utils.paths import get_backup_folder, get_upload_folder


def _mysql_uri(name):
    """按测试库名拼装连接串。"""
    return build_mysql_uri(dict(DB_CONFIG, database=name))


def test_upload_folder_respects_app_config(tmp_path):
    """app.config['UPLOAD_FOLDER'] 必须覆盖默认值。"""
    app = create_app({
        'TESTING': True,
        'DISABLE_SCHEDULER': True,
        'UPLOAD_FOLDER': str(tmp_path / 'uploads'),
    })
    with app.app_context():
        assert get_upload_folder() == str(tmp_path / 'uploads')
    assert get_upload_folder() != str(tmp_path / 'uploads')


def test_backup_folder_respects_app_config(tmp_path):
    """app.config['BACKUP_FOLDER'] 必须覆盖默认值。"""
    app = create_app({
        'TESTING': True,
        'DISABLE_SCHEDULER': True,
        'BACKUP_FOLDER': str(tmp_path / 'backups'),
    })
    with app.app_context():
        assert get_backup_folder() == str(tmp_path / 'backups')
    # 无应用上下文时回落到模块级默认值（测试期已被重定向到临时目录）。
    from backend.utils import paths as paths_module
    assert get_backup_folder() == paths_module.DEFAULT_BACKUP_FOLDER


def test_document_version_files_follow_runtime_config(app, db_session,
                                                      make_user, tmp_path,
                                                      monkeypatch):
    """文档版本文件必须落到运行时配置的目录，而不是默认 backend/uploads。"""
    from backend.services.document_files import version_path
    from backend.services.documents import create_document

    runtime_upload = str(tmp_path / 'uploads_runtime')
    # monkeypatch.setitem 保证用例结束后自动还原 app.config，避免污染 session 级 app。
    monkeypatch.setitem(app.config, 'UPLOAD_FOLDER', runtime_upload)
    admin = make_user('admin', role='admin')
    from tests.helpers import create_node
    parent = create_node(db_session, '根')
    document = create_document(admin, parent.id, '说明', b'hello', '说明.txt')
    db_session.commit()

    path = version_path(document.versions[0])
    assert path.startswith(runtime_upload)
    assert os.path.exists(path)


def test_attachment_files_follow_runtime_config(app, db_session, make_user,
                                                tmp_path, monkeypatch):
    """附件文件必须落到运行时配置的目录。"""
    from backend.services.attachments import save_attachment
    from backend.services.tables import create_table, update_table_structure

    runtime_upload = str(tmp_path / 'uploads_runtime')
    monkeypatch.setitem(app.config, 'UPLOAD_FOLDER', runtime_upload)
    admin = make_user('admin', role='admin')
    from tests.helpers import create_node
    parent = create_node(db_session, '根')
    meta = create_table(admin, parent.id, '表', '', [
        {'display_name': '附件', 'field_type': 'attachment'},
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '附件2', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(
        meta, field, 1, admin, b'x', 'a.txt', 'text/plain'
    )
    db_session.commit()

    stored = os.path.join(runtime_upload, attachment.stored_name)
    assert os.path.exists(stored)
    assert runtime_upload in stored


def test_backup_archive_lands_in_runtime_folder(app, tmp_path, monkeypatch):
    """备份 zip 必须落到 app.config['BACKUP_FOLDER']。"""
    from backend.services import backup as backup_module

    runtime_backup = str(tmp_path / 'backups_runtime')
    monkeypatch.setitem(app.config, 'BACKUP_FOLDER', runtime_backup)
    monkeypatch.setattr(backup_module, 'dump_database',
                        lambda config, target: open(target, 'wb').write(b'-- dump'))
    monkeypatch.setattr(backup_module, '_add_uploads', lambda archive, root: None)

    with app.app_context():
        path = backup_module.create_backup()

    assert os.path.dirname(path) == runtime_backup
    assert os.path.exists(path)
