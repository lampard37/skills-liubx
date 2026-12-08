# 输入文件格式：识别、解析与一致性契约

本文件定义**非纯文本文档**（图片、OpenAPI 接口文档）进入生成流程前的识别、解析与异常处理规则，
并约束「声明层」与「实现层」对文件类型的接收、识别和后续处理保持一致。

> **单一事实源**：支持的扩展名清单以 `SKILL.md`「输入方式」为唯一权威，本文不复制完整清单；
> 代码侧对应 `scripts/inspect_input.py` 的 `SUPPORTED_EXTENSIONS`。三者由
> `tests/test_input_formats.py` 的一致性断言锁定，改动任一处必须同步另两处。

---

## 一、三类输入与处理链路

| 类别 | 代码常量 | 识别与校验 | 解析/转换 | 下游消费规范 |
|---|---|---|---|---|
| 文字文档 | `DOC_FORMATS` | `inspect_input.py` | 文本层提取（docx/pdf 先取文本层，空则判疑似扫描件） | 通用规范 + 按需专项 |
| 图片 | `IMAGE_FORMATS` | `inspect_input.py` → `prepare_image.py` | 视觉/OCR 提取文字（模型侧，非脚本） | 通用规范（图像中文字须回查标注） |
| OpenAPI 接口文档 | `API_FORMATS` | `inspect_input.py` → `parse_openapi.py` | 解析为接口清单 JSON + Markdown | `api-testcases-standard.md` |

**强制顺序**：任何输入都先过 `inspect_input.py`，拿到 `detected_category` 后再分流。
不得跳过识别直接把文件交给生成流程；识别失败（退出码 1）即停止，不静默继续。

**识别三重校验**：
1. 扩展名是否在白名单；
2. 内容魔数是否与扩展名一致（防伪造扩展名、防损坏文件）；
3. 结构校验（OpenAPI 须含顶层 `openapi`/`swagger` 且含 `paths`；文本须 UTF-8；图片须非空）。

---

## 二、图片处理分工（关键约束）

脚本与模型职责严格分离，避免"把图片当文本读"的幻觉：

- **脚本负责**：格式与魔数识别、尺寸解析、SHA-256 登记、异常提示、图片清单落盘。
- **模型负责**：理解图片内容（界面文案、按钮状态、流程箭头、错误提示），
  优先用视觉能力；需要精确文案时再 OCR，并标注来源图片与区域。
- **禁止**：① 把图片二进制当文本读取；② 把 OCR 推断当需求原文而不标注；
  ③ 图片与文字需求冲突时自行取舍——须列入澄清清单请用户确认。
- **留痕**：从图片提取的每条需求条目，在 `.requirement_map.md` 的「需求位置」列标注
  `图片文件名 + 区域描述`，以便 `validate_traceability.py` 回溯。

---

## 三、OpenAPI → 接口用例映射

`parse_openapi.py` 输出的接口清单按下表直接映射到 `api-testcases-standard.md` 的维度：

| OpenAPI 字段 | 映射到的接口规范维度 | 生成用例类型 |
|---|---|---|
| `parameters[].required=true` | 1.1 请求与参数——必填缺失 | 每个必填参数 ≥1 条缺失用例，预期明确错误码 |
| `schema.type/format/enum/minimum/maximum/minLength/maxLength` | 1.1 参数校验/边界值 | 类型错误、格式非法、上下边界、超界 |
| `responses` 中 4xx/5xx | 1.2 响应与错误码 | 每个错误码 ≥1 条，含触发条件与状态码 |
| `security` / `components.securitySchemes` | 1.3 鉴权与权限 | 未带、无效、过期三态；有资源归属时补越权 |
| `operationId` / `path` / `method` | 二、接口标识 | 测试点标题体现「方法 + 路径」 |
| `deprecated` | 风险提示 | 标注为变更影响关注项 |

**注意**：输入的 `.json/.yaml/.yml` 必须是 OpenAPI 文档；
`cases.schema.json` 对应的结构化用例 JSON 是**输出产物**，不能作为需求输入——
`inspect_input.py` 会对此明确报错。

---

## 四、异常提示与回退

提示文案以 `SKILL.md`「失败处理」表为准，本文只补充实现层映射：

| 场景 | 识别结果 | 回退动作 |
|---|---|---|
| 扩展名不支持 | `ext` 不在白名单 | 列出支持格式，请用户转换；不猜测内容类型 |
| 扩展名与内容不符 | `ext_matches_content=false` | 判为疑似伪造/损坏，拒绝进入生成流程 |
| 文件为空 / 非 UTF-8 文本 | `size_bytes=0` / 解码失败 | 提示补充内容或转码后重试 |
| OpenAPI 结构缺失 | `openapi_detected=false` | 提示确认是否为 OpenAPI 文档，不按普通文本生成 |
| YAML 缩进无法解析 | `parse_openapi.py` 返回 1 | 提示改用 JSON 或修正缩进，不静默产出空清单 |
| 图片尺寸无法解析 | `width/height=null`（告警） | 提示人工确认图片是否损坏；内容提取仍需视觉/OCR |
| 图片内容无法辨认 | 模型侧判断 | 列入澄清清单，不臆断界面文案 |

---

## 五、声明层与实现层一致性契约

| 层级 | 载体 | 约束 | 验证方式 |
|---|---|---|---|
| 声明层 | `SKILL.md`「输入方式」「失败处理」、README | 格式集合、顺序、异常提示文案 | 一致性测试解析 SKILL.md 并与脚本常量比对 |
| 识别层 | `scripts/inspect_input.py` | `SUPPORTED_EXTENSIONS` 与声明一致；三重校验 | `--list-formats` / 单测 |
| 解析层 | `scripts/parse_openapi.py`、`scripts/prepare_image.py` | 只消费识别层放行的类别 | 单测覆盖合法与异常样例 |
| 生成层 | `SKILL.md` 工作流步骤 2、`api-testcases-standard.md` | 按 `detected_category` 分流，图片走视觉/OCR | 单测 + golden case 回归 |

**任何格式扩展必须同时修改**：SKILL.md（声明）→ `inspect_input.py`（白名单/魔数）→
对应解析脚本 → 本规范 → README/MAINTENANCE → 测试 → CHANGELOG，缺一不可。

---

## 六、脚本速查

```bash
python3 scripts/inspect_input.py --list-formats --json          # 查看代码侧格式清单
python3 scripts/inspect_input.py <文件...> --json              # 识别与校验
python3 scripts/parse_openapi.py <spec.yaml> --out-md <清单.md> --json
python3 scripts/prepare_image.py <截图.png> --out <图片清单.json> --json
```
