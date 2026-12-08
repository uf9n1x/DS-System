"""文档接口。"""

import os

from flask import Blueprint, Response, jsonify, request, send_file
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.document import DocumentVersion
from ..services.audit import record_audit
from ..services.document_files import (
    PREVIEWABLE,
    extension_of,
    is_pdf,
    version_path,
)
from ..services.document_images import (
    IMAGE_EXTENSIONS as _IMAGE_MIME,
    image_path,
    list_document_images,
    save_document_image,
    sign_image_url,
    verify_image_signature,
)
from ..services.documents import (
    add_version,
    create_document,
    document_payload,
    get_document,
    rename_document,
    rollback_to,
    save_text_content,
)
from ..services.nodes import get_node, soft_delete_subtree
from ..utils.auth import get_current_user
from ..utils.http import content_disposition

bp = Blueprint('documents', __name__, url_prefix='/api/documents')


def _read_upload():
    """读取必填的上传文件。"""
    upload = request.files.get('file')
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    return upload, upload.filename


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_document_endpoint():
    """新建文档并上传首个版本。"""
    user = get_current_user()
    upload, filename = _read_upload()
    parent_id = request.form.get('parent_id', type=int)
    title = (request.form.get('title') or '').strip()
    if not title:
        title = os.path.splitext(filename)[0]

    document = create_document(
        user, parent_id, title, upload, filename,
        request.form.get('description', ''),
    )
    record_audit(
        'document.create',
        target_type='document',
        target_id=document.id,
        target_name=title,
        detail={'filename': filename},
        user=user,
    )
    db.session.commit()
    return jsonify({'document': document_payload(document, user)}), 201


@bp.route('/<int:document_id>', methods=['GET'], strict_slashes=False)
@jwt_required()
def document_detail(document_id):
    """返回文档元数据、版本列表与权限。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    return jsonify({'document': document_payload(document, user)}), 200


@bp.route('/<int:document_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def update_document(document_id):
    """修改标题与说明。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    old_title = None
    if 'title' in data:
        old_title = rename_document(user, document, data['title'])
    if 'description' in data:
        document.description = (data['description'] or '').strip() or None
    record_audit(
        'document.update',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'old_title': old_title},
        user=user,
    )
    db.session.commit()
    return jsonify({'document': document_payload(document, user)}), 200


@bp.route('/<int:document_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def delete_document(document_id):
    """软删除文档节点。"""
    user = get_current_user()
    document = get_document(document_id, user, 'manage')
    node = get_node(document.node_id)
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'document.delete',
        target_type='document',
        target_id=document.id,
        target_name=node.name,
        detail={'batch_id': batch_id},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:document_id>/versions', methods=['POST'], strict_slashes=False)
@jwt_required()
def upload_version(document_id):
    """上传新版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    upload, filename = _read_upload()
    version = add_version(user, document, upload, filename, upload.mimetype)
    record_audit(
        'document.version.upload',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no, 'filename': filename},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict()}), 201


def _version_of(document, version_id):
    """取属于该文档的版本。"""
    version = db.session.get(DocumentVersion, version_id)
    if version is None or version.document_id != document.id:
        raise ApiError('版本不存在', 404)
    return version


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/download',
    methods=['GET'],
    strict_slashes=False,
)
@jwt_required()
def download_version(document_id, version_id):
    """下载指定版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    version = _version_of(document, version_id)
    record_audit(
        'document.download',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()
    response = send_file(
        version_path(version),
        mimetype=version.mime or 'application/octet-stream',
        as_attachment=True,
        download_name=version.filename,
    )
    response.headers['Content-Disposition'] = content_disposition(version.filename)
    return response


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/preview',
    methods=['GET'],
    strict_slashes=False,
)
@jwt_required()
def preview_version(document_id, version_id):
    """预览指定版本；仅下载类文件拒绝预览。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    version = _version_of(document, version_id)
    extension = extension_of(version.filename)
    if extension not in PREVIEWABLE:
        raise ApiError('该文件类型不支持在线预览，请下载查看', 400)
    record_audit(
        'document.preview',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()

    if extension in ('txt', 'md'):
        return Response(
            version.content_text or '',
            mimetype='text/plain',
            headers={
                'Content-Disposition': content_disposition(version.filename, True)
            },
        )
    if extension in ('jpg', 'jpeg', 'png'):
        return send_file(
            version_path(version),
            mimetype=version.mime or f'image/{extension}',
            as_attachment=False,
            download_name=version.filename,
        )
    return send_file(
        version_path(version),
        mimetype=version.mime or (
            'application/pdf' if is_pdf(version.filename) else None
        ),
        as_attachment=False,
        download_name=version.filename,
    )


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/rollback',
    methods=['POST'],
    strict_slashes=False,
)
@jwt_required()
def rollback_version(document_id, version_id):
    """回滚到指定版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'manage')
    _version_of(document, version_id)
    version = rollback_to(user, document, version_id)
    record_audit(
        'document.rollback',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'from_version': version_id, 'new_version': version.version_no},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict()}), 201


@bp.route('/<int:document_id>/content', methods=['PUT'], strict_slashes=False)
@jwt_required()
def save_content(document_id):
    """txt/md 内置编辑器保存。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    version = save_text_content(user, document, data.get('content'))
    record_audit(
        'document.content.save',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict(include_content=True)}), 200


@bp.route('/<int:document_id>/images', methods=['POST'], strict_slashes=False)
@jwt_required()
def upload_document_image(document_id):
    """上传 Markdown 内嵌图片，返回签名 URL。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    upload, filename = _read_upload()
    saved = save_document_image(user, document, upload, filename)
    record_audit(
        'document.image.upload',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'name': saved['name'], 'size': saved['size']},
        user=user,
    )
    db.session.commit()
    return jsonify({
        'image': {
            **saved,
            'url': sign_image_url(document.id, saved['name']),
        },
    }), 201


@bp.route('/<int:document_id>/images/sign', methods=['POST'], strict_slashes=False)
@jwt_required()
def resign_document_images(document_id):
    """为文档已有图片批量换发签名 URL。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    return jsonify({
        'images': [
            {'name': name, 'url': sign_image_url(document.id, name)}
            for name in list_document_images(document)
        ],
    }), 200


@bp.route(
    '/<int:document_id>/images/<name>',
    methods=['GET'],
    strict_slashes=False,
)
def read_document_image(document_id, name):
    """按签名读取图片；不校验 JWT，只校验签名与有效期。"""
    exp = request.args.get('exp', type=int)
    sig = request.args.get('sig', '')
    if not verify_image_signature(document_id, name, exp, sig):
        raise ApiError('图片链接无效或已过期', 403)
    path = image_path(document_id, name)
    if not os.path.exists(path):
        raise ApiError('图片不存在', 404)
    return send_file(path, mimetype=_IMAGE_MIME.get(
        name.rsplit('.', 1)[-1].lower(), 'application/octet-stream',
    ))
