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

## 3. 配置现有生图工具与 Blender 方法论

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

### Blender

Blender 在系统中承担确定性 3D 资产生产，不替代 AI 场景探索。程序已加入 Blender 方法论：

1. 模型接入。
2. 几何整理。
3. PBR 材质制作。
4. 相机与灯光模板。
5. 渲染预设。
6. 资产质检。
7. 资产入库与复用。

配置 `config/generators.json`：

```json
"blender_render": {
  "type": "blender",
  "executable": "blender",
  "template_path": "D:/templates/product_scene.blend",
  "render_script_path": "./scripts/blender_render_template.py",
  "timeout": 1800
}
```

可通过界面或 API 创建 Blender 渲染任务，输出类型包括：

- `transparent_product`：透明底产品渲染。
- `multi_angle`：多角度渲染。
- `turntable`：转台序列。
- `exploded_view`：结构爆炸图。
- `material_detail`：材质特写。
- `packaging`：包装与礼盒渲染。
- `scene_prop`：3D 道具与场景块。

Blender 渲染结果进入候选库，可继续参与质检、真实产品合成和平台导出。最终产品结构以 Blender 标准化资产或实拍图为准，AI 只负责场景、氛围和构图候选。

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

系统会生成点击率、转化率、加购率、退货率摘要，并作为一条数据洞察写入项目。

### 数据回流验证闭环（推荐替代旧的数据复盘）

单纯汇总指标不等于"学习"。完整闭环按以下步骤使用：

1. 定义竞品选择规则（人定义层级/平台/价位/关键词）：
   ```text
   PUT /api/projects/{project_id}/competitor-criteria
   ```
2. 竞品分析后生成视觉规则假设（默认 status=hypothesis）：
   ```text
   POST /api/projects/{project_id}/rules/generate
   ```
3. 勾选要采用的规则，应用到图片任务（供后续归因）：
   ```text
   POST /api/projects/{project_id}/rules/apply
   ```
4. 上架后录入指标，录入时用 `rule_ids` 关联到具体规则：
   ```text
   POST /api/projects/{project_id}/metrics
   ```
5. 回流验证：把指标按规则归因，与项目基线对比，更新规则状态：
   ```text
   POST /api/projects/{project_id}/rules/validate
   GET  /api/projects/{project_id}/rules
   GET  /api/projects/{project_id}/rules/validations
   ```

判定规则：
- 覆盖样本少于 2 条或曝光为 0，判为 inconclusive，规则保持 hypothesis。
- CTR 高于项目基线，判为 validated，规则升级为可复用模板并提升置信度。
- CTR 低于项目基线，判为 rejected，规则被标记失效并降低置信度。

只有 validated 的规则应进入下一个产品的模板库。

## 9. 推荐试跑

1. 创建儿童保温杯项目，并填写竞品选择规则（人定义）。
2. 上传真实产品主图、角度图、细节图和包装图。
3. 按竞品选择规则添加 3–5 个竞品链接；无法公开采集时上传截图。
4. 提炼竞品洞察。
5. 生成视觉 Brief 与 8 张图片规格。
6. 从洞察生成视觉规则假设，勾选要采用的规则并应用到图片任务。
7. 使用 Mock 跑通任务链路，再切换到真实 CLI/HTTP 生成器。
8. 如需 3D 资产，配置 Blender 模板并创建透明底、多角度、爆炸图或包装渲染任务。
9. 选择候选，合成真实产品，导出平台文件。
10. 人工审核后上架，并回流上架指标。
11. 执行规则验证，把 validated 规则沉淀为下一个产品的模板，进入下一轮循环。
