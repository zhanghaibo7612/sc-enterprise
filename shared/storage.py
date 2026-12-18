# -*- coding: utf-8 -*-
"""
对象存储抽象层 —— 仿原站 S3/MinIO + 预签名 URL 设计。
通过 STORAGE_BACKEND 环境变量切换实现：
  - local  ：本地文件系统（默认，零依赖）
  - minio  ：S3 兼容对象存储（需安装 minio 包并配置端点）
业务代码只依赖 StorageBackend 接口，不关心底层实现。
"""
import os
import uuid
import hashlib
from abc import ABC, abstractmethod

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_ROOT = os.path.join(BASE, "data", "objects")


def _setting(key, default):
    """配置中心优先，环境变量兜底（管理界面改动即时生效）。"""
    try:
        from shared import config_store as CFG
        return CFG.setting(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)


class StorageBackend(ABC):
    @abstractmethod
    def put(self, data: bytes, ext: str = "") -> dict:
        """存储对象，返回 {key, size, etag}"""
        pass

    @abstractmethod
    def get_path(self, key: str) -> str:
        """返回可读取的本地路径（用于 FileResponse）"""
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        pass

    @abstractmethod
    def presign_upload(self, key: str, expires: int = 3600) -> dict:
        """生成预签名上传信息"""
        pass

    @abstractmethod
    def presign_download(self, key: str, expires: int = 3600) -> str:
        """生成预签名下载 URL"""
        pass


class LocalStorage(StorageBackend):
    def __init__(self):
        os.makedirs(LOCAL_ROOT, exist_ok=True)

    def _path(self, key):
        return os.path.join(LOCAL_ROOT, key)

    def put(self, data: bytes, ext: str = "") -> dict:
        key = f"{uuid.uuid4().hex}{ext}"
        with open(self._path(key), "wb") as f:
            f.write(data)
        return {"key": key, "size": len(data), "etag": hashlib.md5(data).hexdigest()}

    def get_path(self, key: str) -> str:
        return self._path(key)

    def delete(self, key: str) -> bool:
        p = self._path(key)
        if os.path.exists(p):
            os.remove(p)
            return True
        return False

    def presign_upload(self, key: str, expires: int = 3600) -> dict:
        return {"url": f"/api/asset-server/asset/upload-direct?key={key}", "method": "PUT", "expires_in": expires,
                "headers": {}, "backend": "local"}

    def presign_download(self, key: str, expires: int = 3600) -> str:
        return f"/api/asset-server/asset/file?key={key}&expires={expires}"


class MinioStorage(StorageBackend):
    """S3 兼容实现（接口预留）。配置 MINIO_ENDPOINT / MINIO_BUCKET / MINIO_KEY / MINIO_SECRET 启用。"""
    def __init__(self):
        from minio import Minio
        self.client = Minio(
            _setting("MINIO_ENDPOINT", "127.0.0.1:9000"),
            access_key=_setting("MINIO_KEY", "minioadmin"),
            secret_key=_setting("MINIO_SECRET", "minioadmin"),
            secure=str(_setting("MINIO_SECURE", "false")).lower() == "true",
        )
        self.bucket = _setting("MINIO_BUCKET", "prism-assets")
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def put(self, data: bytes, ext: str = "") -> dict:
        import io
        key = f"{uuid.uuid4().hex}{ext}"
        result = self.client.put_object(self.bucket, key, io.BytesIO(data), len(data), content_type="application/octet-stream")
        return {"key": key, "size": len(data), "etag": result.etag}

    def get_path(self, key: str) -> str:
        # MinIO 需通过 presign_download 获取 URL；此处返回占位，调用方应使用 URL
        raise RuntimeError("MinIO backend: use presign_download() instead of get_path()")

    def delete(self, key: str) -> bool:
        self.client.remove_object(self.bucket, key)
        return True

    def presign_upload(self, key: str, expires: int = 3600) -> dict:
        url = self.client.presigned_put_object(self.bucket, key, expires=_td(expires))
        return {"url": url, "method": "PUT", "expires_in": expires, "headers": {}, "backend": "minio"}

    def presign_download(self, key: str, expires: int = 3600) -> str:
        return self.client.presigned_get_object(self.bucket, key, expires=_td(expires))


def _td(seconds):
    from datetime import timedelta
    return timedelta(seconds=seconds)


def get_storage() -> StorageBackend:
    backend = str(_setting("STORAGE_BACKEND", "local")).lower()
    if backend == "minio":
        return MinioStorage()
    return LocalStorage()
