"""文档接口端到端测试。"""

from io import BytesIO

from backend.models.document import Document, DocumentVersion


def _category(client, headers, name='项目'):
    """通过接口建分类。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']


def _document(client, headers, parent_id, title='说明', content=b'hello'):
    """通过接口上传文档。"""
    response = client.post('/api/documents', data={
        'parent_id': str(parent_id),
        'title': title,
        'file': (BytesIO(content), f'{title}.txt'),
    }, headers=headers, content_type='multipart/form-data')
    assert response.status_code == 201, response.get_json()
    return response.get_json()['document']


def test_document_upload_and_detail(client, login, make_user):
    """上传后详情包含版本与权限。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    detail = client.get(f"/api/documents/{document['id']}", headers=headers)

    assert detail.status_code == 200
    payload = detail.get_json()['document']
    assert payload['permission'] == 'manage'
    assert payload['versions'][0]['version_no'] == 1
    assert payload['is_pdf'] is False
    assert payload['can_edit_text'] is True


def test_upload_new_version_endpoint(client, login, make_user):
    """上传新版本后版本号递增。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    response = client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'v2'), '说明.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 201
    assert response.get_json()['version']['version_no'] == 2


def test_pdf_new_version_rejected_by_api(client, login, make_user):
    """PDF 上传新版本返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    response = client.post('/api/documents', data={
        'parent_id': str(category['id']),
        'title': '报告',
        'file': (BytesIO(b'%PDF-1.4'), '报告.pdf'),
    }, headers=headers, content_type='multipart/form-data')
    document = response.get_json()['document']

    denied = client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'%PDF-1.4 new'), '报告.pdf')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert denied.status_code == 400
    assert 'PDF' in denied.get_json()['error']


def test_download_specific_version(client, login, make_user):
    """按版本下载返回原始内容。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'], content=b'first')
    version = document['versions'][0]

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/download",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.data == b'first'
    assert 'attachment' in response.headers['Content-Disposition']


def test_preview_requires_view_permission(client, login, make_user):
    """无 view 权限预览返回 403。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    version = document['versions'][0]

    headers = login(user)
    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']


def test_preview_streams_inline(client, login, make_user):
    """有权限时预览返回 inline 响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    version = document['versions'][0]

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 200
    assert 'inline' in response.headers['Content-Disposition']


def test_preview_rejects_download_only_types(client, login, make_user):
    """PPT 与压缩包不支持在线预览，返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)

    for filename in ('汇报.pptx', '归档.zip'):
        response = client.post('/api/documents', data={
            'parent_id': str(category['id']),
            'title': filename,
            'file': (BytesIO(b'payload'), filename),
        }, headers=headers, content_type='multipart/form-data')
        assert response.status_code == 201, response.get_json()
        document = response.get_json()['document']
        version = document['versions'][0]

        preview = client.get(
            f"/api/documents/{document['id']}/versions/{version['id']}/preview",
            headers=headers,
        )
        assert preview.status_code == 400
        assert '不支持在线预览' in preview.get_json()['error']

        download = client.get(
            f"/api/documents/{document['id']}/versions/{version['id']}/download",
            headers=headers,
        )
        assert download.status_code == 200
        assert download.data == b'payload'


def test_preview_serves_image_inline(client, login, make_user):
    """图片走浏览器原生预览，返回 image/* 的 inline 响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    png = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
        b'\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
    )

    created = client.post('/api/documents', data={
        'parent_id': str(category['id']),
        'title': '现场照片',
        'file': (BytesIO(png), '现场照片.png'),
    }, headers=headers, content_type='multipart/form-data')
    assert created.status_code == 201, created.get_json()
    document = created.get_json()['document']
    version = document['versions'][0]
    assert document['can_preview'] is True

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.mimetype.startswith('image/')
    assert response.data == png


def test_save_text_content_endpoint(client, login, make_user):
    """内置编辑保存生成新版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    response = client.put(
        f"/api/documents/{document['id']}/content",
        json={'content': '网页编辑'},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json()['version']['version_no'] == 2
    assert response.get_json()['version']['content_text'] == '网页编辑'


def test_rollback_endpoint(client, login, make_user):
    """回滚生成新版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'], content=b'first')
    client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'second'), '说明.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )
    first = document['versions'][0]

    response = client.post(
        f"/api/documents/{document['id']}/versions/{first['id']}/rollback",
        headers=headers,
    )

    assert response.status_code == 201
    assert response.get_json()['version']['version_no'] == 3


def test_rename_and_delete_document(client, login, make_user, db_session):
    """改名生效，删除进入回收站。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    renamed = client.put(
        f"/api/documents/{document['id']}",
        json={'title': '新标题', 'description': '新说明'},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.get_json()['document']['title'] == '新标题'

    deleted = client.delete(f"/api/documents/{document['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.get_json()['batch_id']
    db_session.expire_all()
    assert db_session.get(Document, document['id']).node.deleted_at is not None


def test_delete_document_requires_manage(client, login, make_user):
    """edit 权限用户不能删除文档。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'edit',
    }, headers=admin_headers)

    headers = login(user)
    response = client.delete(f"/api/documents/{document['id']}", headers=headers)

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']


def test_edit_user_can_rename_document(client, login, make_user):
    """edit 用户按规格可以重命名文档。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user',
        'principal_id': user.id,
        'permission': 'edit',
    }, headers=admin_headers)

    headers = login(user)
    renamed = client.put(
        f"/api/documents/{document['id']}",
        json={'title': '编辑者改名'},
        headers=headers,
    )

    assert renamed.status_code == 200, renamed.get_json()
    assert renamed.get_json()['document']['title'] == '编辑者改名'


def test_edit_user_cannot_rename_category_or_table(client, login, make_user):
    """edit 用户仍不能改分类名或表显示名。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    table = client.post('/api/tables', json={
        'parent_id': category['id'],
        'display_name': '编辑权限表',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }, headers=admin_headers).get_json()['table']
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user',
        'principal_id': user.id,
        'permission': 'edit',
    }, headers=admin_headers)

    headers = login(user)
    category_rename = client.put(
        f"/api/nodes/{category['id']}", json={'name': '越权改名'}, headers=headers
    )
    table_rename = client.put(
        f"/api/tables/{table['id']}",
        json={'version': table['version'], 'display_name': '越权表名'},
        headers=headers,
    )

    assert category_rename.status_code == 403
    assert table_rename.status_code == 403
    assert '权限' in category_rename.get_json()['error']
    assert '权限' in table_rename.get_json()['error']


def test_chinese_document_download_ascii_fallback_not_empty(
    client, login, make_user
):
    """中文名文档下载的 ASCII 回退名不能为空主体。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    response = client.post('/api/documents', data={
        'parent_id': str(category['id']),
        'title': '中文说明',
        'file': (BytesIO(b'hello'), '中文说明.txt'),
    }, headers=headers, content_type='multipart/form-data')
    document = response.get_json()['document']
    version = document['versions'][0]

    download = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/download",
        headers=headers,
    )

    disposition = download.headers['Content-Disposition']
    fallback = disposition.split('filename="', 1)[1].split('"', 1)[0]
    assert fallback
    assert fallback != '.txt'
    assert fallback.endswith('.txt')


def test_text_preview_content_type_single_charset(client, login, make_user):
    """txt 预览的 Content-Type 只允许一个 charset。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    version = document['versions'][0]

    preview = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert preview.status_code == 200
    assert preview.headers['Content-Type'].count('charset=') == 1


def test_purge_document_removes_versions_and_files(
    client, login, make_user, db_session
):
    """彻底删除文档时版本文件与记录一起清理。"""
    from backend.services.recycle_bin import purge_batch
    from backend.services.document_files import version_path

    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    version_id = document['versions'][0]['id']
    version = db_session.get(DocumentVersion, version_id)
    path = version_path(version)

    deleted = client.delete(f"/api/documents/{document['id']}", headers=headers)
    purge_batch(admin, deleted.get_json()['batch_id'], '说明')
    db_session.commit()

    assert db_session.get(Document, document['id']) is None
    assert not __import__('os').path.exists(path)


def test_upload_image_and_read_with_signature(client, login, make_user):
    """上传图片返回签名 URL，签名可读、篡改 403。"""
    admin = make_user('imgapi', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'\x89PNG\r\n\x1a\n'), 'p.png')},
        headers=headers, content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201
    url = uploaded.get_json()['image']['url']

    ok = client.get(url)
    assert ok.status_code == 200
    assert ok.mimetype == 'image/png'

    broken = client.get(url.replace('sig=', 'sig=0'))
    assert broken.status_code == 403


def test_resign_returns_urls_for_existing_images(client, login, make_user):
    """批量换签返回所有图片。"""
    admin = make_user('imgapi2', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'a.png')},
        headers=headers, content_type='multipart/form-data',
    )

    resigned = client.post(
        f"/api/documents/{document['id']}/images/sign", headers=headers,
    )
    assert resigned.status_code == 200
    images = resigned.get_json()['images']
    assert len(images) == 1
    assert images[0]['url'].startswith('/api/documents/')


def test_read_image_requires_valid_signature_not_jwt(client, login, make_user):
    """图片读取只校验签名：无 JWT 可读，签名错误 403。"""
    admin = make_user('imgapi3', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'a.png')},
        headers=headers, content_type='multipart/form-data',
    )
    url = uploaded.get_json()['image']['url']

    # 不带任何 Authorization 头也能读（<img> 的真实行为）
    assert client.get(url).status_code == 200
    assert client.get(f"{url.split('?')[0]}?exp=1&sig=bad").status_code == 403
    assert client.get(url.split('?')[0]).status_code == 403


def test_read_image_with_non_ascii_signature_returns_403(client, login, make_user):
    """非 ASCII 签名按无效签名返回 403，而不是 500。"""
    from urllib.parse import parse_qs, urlencode, urlparse

    admin = make_user('imgnonascii', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'a.png')},
        headers=headers, content_type='multipart/form-data',
    )
    parsed = urlparse(uploaded.get_json()['image']['url'])
    exp = parse_qs(parsed.query)['exp'][0]
    bad_url = f"{parsed.path}?{urlencode({'exp': exp, 'sig': '篡改'})}"

    response = client.get(bad_url)

    assert response.status_code == 403


def test_image_upload_requires_edit_permission(client, login, make_user):
    """仅 view 权限的普通用户不能上传图片。"""
    admin = make_user('imgviewadmin', role='admin')
    viewer = make_user('imgviewer')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user',
        'principal_id': viewer.id,
        'permission': 'view',
    }, headers=admin_headers)

    response = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'viewer.png')},
        headers=login(viewer), content_type='multipart/form-data',
    )

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']


def test_image_sign_denied_without_any_permission(client, login, make_user):
    """无文档权限的用户不能批量换签。"""
    admin = make_user('imgsignadmin', role='admin')
    outsider = make_user('imgsignoutsider')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])

    response = client.post(
        f"/api/documents/{document['id']}/images/sign",
        headers=login(outsider),
    )

    assert response.status_code == 403
    assert '权限' in response.get_json()['error']


def test_image_upload_records_audit(client, login, make_user):
    """上传图片写入 document.image.upload 审计。"""
    from backend.models.audit import AuditLog

    admin = make_user('imgaudit', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    uploaded = client.post(
        f"/api/documents/{document['id']}/images",
        data={'file': (BytesIO(b'png'), 'audit.png')},
        headers=headers, content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201
    image = uploaded.get_json()['image']

    log = AuditLog.query.filter_by(
        action='document.image.upload', target_id=document['id'],
    ).one()

    assert log.target_type == 'document'
    assert log.user_id == admin.id
    assert log.detail == {'name': image['name'], 'size': image['size']}


def test_read_image_missing_file_and_expired_signature(
    client, login, make_user
):
    """合法签名但文件缺失返回 404；过期签名返回 403。"""
    from backend.services.document_images import sign_image_url

    admin = make_user('imgedge', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    missing = sign_image_url(document['id'], 'abc12345.png')
    expired = sign_image_url(document['id'], 'abc12345.png', ttl=-1)

    assert client.get(missing).status_code == 404
    assert client.get(expired).status_code == 403
