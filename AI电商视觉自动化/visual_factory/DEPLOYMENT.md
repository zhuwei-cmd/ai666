# 专用设备部署与接入说明

## 1. 部署前准备

- Windows 10/11 或 Linux。
- Python 3.11+。
- 足够本地磁盘空间，建议为每个项目预留 2–5GB。
- 如需中文字体合成，配置系统中文字体路径。
- 如需连接现有生图工具，准备其 CLI、HTTP API 或 ComfyUI 工作流。

## 2. 安装步骤

```bash
python -m venv .venv
```

Windows：

```bash
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Linux/macOS：

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

初始化并启动：

```bash
python scripts/init_db.py
python run.py
```

访问 `http://127.0.0.1:8000`。

## 3. 配置现有生图工具

编辑 `config/generators.json`。

### CLI 工具

```json
"local_cli": {
  "type": "cli",
  "command": ["python", "generate.py"],
  "args": ["--prompt", "{prompt}", "--output-dir", "{output_dir}", "--count", "{count}"],
  "timeout": 600
}
```

### HTTP API

```json
"http_image_api": {
  "type": "http",
  "url": "http://127.0.0.1:9000/generate",
  "method": "POST",
  "headers": {},
  "timeout": 600
}
```

API 请求包含：`job_id`、`prompt`、`negative_prompt`、`reference_assets`、`width`、`height`、`seed`、`count`、`mode`、`output_dir`。

响应建议返回：

```json
{"candidates": ["D:/path/candidate_01.png"]}
```

### ComfyUI

配置 `base_url` 与 `workflow_path`。在工作流中指定提示词节点 ID，通过任务参数 `prompt_node_id` 与 `negative_node_id` 注入。

ComfyUI 当前适配器负责提交工作流；批量生产时建议再增加 history/output 文件回收适配器。

## 4. 平台规格

编辑 `config/platforms.json`，增加平台、尺寸、格式与文件大小限制。

## 5. 字体配置

在 `.env` 中设置：

```text
VF_FONT_PATH=C:/Windows/Fonts/msyh.ttc
```

## 6. 数据与备份

- 数据库：`data/visual_factory.db`。
- 项目资产与交付：`storage/projects/`。
- 竞品原始快照：`storage/competitors/`。
- 定期备份整个 `data/` 与 `storage/` 目录。

## 7. 竞品持续更新

程序提供竞品更新计划 API 和手动运行脚本。生产环境建议使用操作系统的定时任务调用：

```bash
python scripts/refresh_competitors.py --project-id P001
```

或不指定项目，运行所有启用计划：

```bash
python scripts/refresh_competitors.py
```

Windows 可使用“任务计划程序”，Linux/macOS 可使用 cron。建议每日或每周运行，具体频率按类目变化速度设置。

## 8. 数据复盘

通过 `POST /api/projects/{project_id}/metrics` 写入曝光、点击、转化、加购、退货和成交额，然后调用：

```text
POST /api/projects/{project_id}/learning-report
```

系统会生成点击率、转化率、加购率、退货率摘要，并作为一条数据洞察写入项目，供下一轮 Brief 和模板优化使用。

## 9. 推荐试跑

1. 创建儿童保温杯项目。
2. 上传真实产品主图、角度图、细节图和包装图。
3. 添加 3–5 个竞品链接；无法公开采集时上传截图。
4. 提炼竞品洞察。
5. 生成视觉 Brief 与 8 张图片规格。
6. 使用 Mock 跑通任务链路。
7. 切换到真实 CLI/HTTP 生成器。
8. 选择候选，合成真实产品，导出平台文件。
9. 人工审核后上架。
