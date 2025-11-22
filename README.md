# FastAPI 文件服务

基于 FastAPI 的文件上传与静态访问服务，支持按照日期归档文件与定期清理过期文件。运行环境为 Python 3.10.12。

## 快速开始

1. 复制配置示例：
   ```bash
   cp .env.example .env
   ```
2. 根据需要修改 `.env`：
   - `STORAGE_ROOT`：持久文件根目录；
   - `TMP_ROOT`：临时文件目录；
   - `BASE_URL`：对外访问域名（无需结尾 `/`）；
   - `RETENTION_DAYS` 与 `TMP_RETENTION_DAYS`：文件保留天数（`-1` 表示不清理）；
   - `UPLOAD_MAX_SIZE`：单个文件允许的最大字节数。
3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
4. 启动服务：
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

应用启动时会创建已配置的持久目录与临时目录，并启动 APScheduler 定时任务（持久目录每日检查一次，临时目录每小时检查一次）以删除超过保留天数的文件以及空目录。

## 简单测试

确认服务已运行后，可执行以下命令测试上传接口：

```bash
python test.py --url http://127.0.0.1:8000/upload --path files --filename demo.txt --size 512 --download
```

脚本会向指定接口上传内存生成的文件，并在 `--download` 参数开启时验证返回的下载链接。

## API

### `POST /upload`

表单字段：
- `file`：待上传的文件（`multipart/form-data`）；
- `filename`：原始文件名，用于确定后缀；
- `path`（可选）：`files`/`storage`/`default` 表示持久存储，`tmp` 表示临时目录。

返回示例：

```json
{
  "url": "http://example.com/files/20251122/0c35f7d1f8a54d8a8b7b6e31b613d9d3.png",
  "size": 12345,
  "path": "files/20251122/0c35f7d1f8a54d8a8b7b6e31b613d9d3.png"
}
```

文件会按 `YYYYMMDD` 自动落入对应目录，文件名替换为 `uuid4` 并保留原始后缀。

示例命令：
```bash
curl -F "file=@/path/to/local.png" \
     -F "filename=avatar.png" \
     -F "path=files" \
     http://localhost:8000/upload
```

### `GET /files/...` 与 `GET /tmp/...`

通过静态资源挂载直接访问存储在 `STORAGE_ROOT` 与 `TMP_ROOT` 中的文件。例如：

```
http://example.com/files/20251122/<uuid>.png
http://example.com/tmp/20251122/<uuid>.zip
```

### `GET /healthz`

返回服务运行状态。

## Nginx 参考配置

```
server {
    listen 8080;
    server_name file.myard.cn;

    client_max_body_size 50m;

    location /files/ {
        alias /root/data/files/;
        autoindex off;
    }

    location /tmp/ {
        alias /root/data/tmp/;
        autoindex off;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

根据实际需要调整 `client_max_body_size` 与目录路径。

## 其他说明

- 使用 APScheduler 的 `AsyncIOScheduler` 驱动定期清理，清理时会尝试删除空目录。
- 将 `.env` 中的 `RETENTION_DAYS` 设为 `-1` 可关闭长期目录清理；设置为 `0` 则会在下次任务执行时立即清空对应目录。
- 若需修改上传大小限制或清理频率，可在代码中调整相应配置与调度间隔。
