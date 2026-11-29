# GitModel Hub

一个本地运行的**模型 API 网关**：用个人 GitHub Copilot 订阅作为后端，对外同时暴露
**OpenAI 兼容** 与 **Anthropic 兼容** 接口，可直接给 **Codex**、**Claude Code**、
OpenAI / Anthropic SDK、`curl` 等下游客户端使用。自带一个 **Web 门户**，支持
GitHub 登录、token 用量统计与费用估算、API key 管理。

> ⚠️ **免责声明**：在 IDE 正常编辑流程之外使用 Copilot 订阅违反 GitHub Copilot
> 服务条款，账号有被封风险。本项目仅供 **个人学习研究**，请勿用于生产或对外服务。

---

## ✨ 功能

- **OpenAI 兼容**：`GET /v1/models`、`POST /v1/chat/completions`、`POST /v1/responses`（含流式）、
  `POST /v1/embeddings`、`POST /v1/images/generations`、`POST /v1/images/edits`
- **决策模型**：`POST /v1/decisions`（如 `gpt-6-luna-decisions`）、`POST /v1/systemone`（如 `microsoft-decision-1-1`），请求体原样透传
- **Anthropic 兼容**：`POST /v1/messages`（含流式、工具调用 `tool_use` / `tool_result`、图片输入）
- **自动鉴权**：完成 Copilot 两段式鉴权（长期 OAuth token → 短期 API token，内存缓存并自动续期）
- **模型名兼容**：官方 Anthropic 模型 ID 自动映射到 Copilot slug，未识别的名字原样透传
- **Web 门户**
  - GitHub Device Flow 登录
  - 用量统计：总量 / 按模型 / 按天趋势 / 最近请求明细
  - **费用估算**：按可配置的模型单价（美元 / 百万 token）换算预估成本
  - 可用模型列表
  - 生成 / 复制 / 吊销下游客户端用的本地 API key
- **安全**
  - 后台账号密码登录（默认 `admin` / `admin`，**首次使用请立即修改**）
  - 登录失败限流（按 IP 锁定，防暴力破解）
  - `/v1/*` 可选 API key 鉴权

---

## 🚀 快速开始

### 本地运行（可选）

> 不想在宿主机安装 Python？直接用下面的 [Dev Container](#dev-container)，
> 环境与依赖都在容器内自动就绪。

```powershell
pip install -r requirements.txt
python -m hub
```

默认监听 `http://127.0.0.1:8088`，浏览器打开即可看到门户。

1. 用默认账号 `admin` / `admin` 登录后台（**随后在「设置」里改掉**）。
2. 在「概览」点击「开始登录」，按提示完成 GitHub 授权（Device Flow）。
3. 在「API Keys」生成一个 key 给下游客户端使用。

### Dev Container

已内置 [Dev Container](https://containers.dev/) 配置（`.devcontainer/devcontainer.json`），
基于官方 `python:3.13` 镜像（与生产对齐），用 **pip** 安装依赖。

在 VS Code 中安装 **Dev Containers** 扩展后，命令面板执行
**Dev Containers: Reopen in Container**，容器创建时会自动
`pip install -r requirements.txt`。随后在容器内运行：

```bash
python -m hub
```

容器已绑定 `0.0.0.0:8088` 并转发到宿主机，浏览器打开 `http://localhost:8088` 即可。

#### 内置工具与部署

容器通过 Dev Container Features 预装了 **Terraform** 与 **Azure CLI**，可直接在容器内
部署 `infra/`（见下方 Azure 一节）。首次部署前需先登录 Azure：

```bash
az login        # 无浏览器环境会给出 device code，在宿主机浏览器完成
cd infra && terraform apply
```

> ⚠️ **Terraform 版本对齐**：容器内的 Terraform 锁定为 `1.9.8`，与宿主机工具链一致。
> 因为 `infra/terraform.tfstate` 在宿主机与容器间共享，而 state 文件**不向后兼容**，
> 切勿在容器内升级 Terraform，否则宿主机将无法再读取该 state。
>
> `.devcontainer/devcontainer-lock.json` 锁定了 Features 的精确版本（类似
> `package-lock.json`），请一并提交以保证团队/CI 构建一致。

### Docker

```bash
docker compose up -d --build
```

数据（SQLite，含 Copilot token / 后台凭据 / 用量）持久化到 `./db-container`。

---

## ⚙️ 配置（环境变量 / `.env`）

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `HUB_HOST` | `127.0.0.1` | 监听地址 |
| `HUB_PORT` | `8088` | 端口 |
| `HUB_DATA_DIR` | 项目下 `db/` | SQLite 与 token 存放目录 |
| `HUB_REQUIRE_AUTH` | `false` | 为 `true` 时 `/v1/*` 必须带有效 key（对外暴露时建议开启） |
| `HUB_ADMIN_TOKEN` | 空 | 可选的后台「万能令牌」，带 `x-admin-token` 即放行，免账号密码 |
| `HUB_LOGIN_MAX_FAILS` | `5` | 同一 IP 连续登录失败多少次后锁定（设 `0` 禁用限流） |
| `HUB_LOGIN_LOCK_SECONDS` | `900` | 锁定时长（秒） |
| `COPILOT_OAUTH_TOKEN` | 空 | 直接注入已有的 `ghu_…` token，跳过登录 |

---

## 🔌 客户端接入

> 以下模型名为撰写时的可用模型，实际以门户「模型」页 / `GET /v1/models` 为准。
> OpenAI 系模型推荐走 **Responses API**（`/v1/responses`）；Codex 等新客户端只支持这种方式。

### Codex（Responses API）

在 `~/.codex/config.toml` 中添加一个自定义 provider：

```toml
model_provider = "gitmodel"
model = "gpt-6.1-sol"

[model_providers.gitmodel]
name = "GitModel Hub"
base_url = "http://127.0.0.1:8088/v1"
wire_api = "responses"
env_key = "GITMODEL_API_KEY"
requires_openai_auth = false
```

key 通过环境变量提供，不要写进配置文件：

```bash
export GITMODEL_API_KEY="<门户生成的 key>"
# 模型: gpt-6.1-sol / gpt-6.2-sol / gpt-5.3-codex ...
```

### OpenAI SDK / curl（Responses API）

```bash
curl http://127.0.0.1:8088/v1/responses \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-6.1-sol","input":"say ok"}'
```

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8088/v1", api_key="<门户生成的 key>")
print(client.responses.create(model="gpt-6.1-sol", input="say ok").output_text)
```

`POST /v1/chat/completions` 同样可用，适合只支持 Chat Completions 的旧客户端。

### Claude Code / Anthropic

```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:8088"
export ANTHROPIC_AUTH_TOKEN="<门户生成的 key>"
# 模型: claude-opus-5.5 / claude-sonnet-5.5 / claude-haiku-5.5 ...
```

### Google Gemini（Chat Completions）

Gemini **只支持** `/v1/chat/completions`，调用 `/v1/responses` 会返回 `400`：

```bash
curl http://127.0.0.1:8088/v1/chat/completions \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gemini-3.8-flash","max_tokens":2048,"messages":[{"role":"user","content":"say ok"}]}'
# 模型: gemini-3.8-flash / gemini-4-argon / gemini-4-neon ...
```

> **注意**：Gemini 是推理模型，可见输出前会先消耗大量 reasoning token，`max_tokens`
> 请给大些（如 `2048`），否则容易被推理占满导致输出被截断。

> **模型名兼容**：直接传 Copilot 的 slug（如 `claude-sonnet-5.5`）即可；也支持部分官方
> Anthropic 模型 ID 与别名（如 `claude-sonnet-latest`、`claude-3-5-haiku-20241022`），
> 网关会自动映射到对应的 Copilot slug，未识别的名字按原样透传。映射表见
> `hub/anthropic_adapter.py` 的 `MODEL_ALIASES`。
>
> **图片输入（多模态）** 已支持：网关在检测到图片内容时自动附加
> `Copilot-Vision-Request: true` 头。

### Embedding 与决策模型

这几类模型出现在模型列表里，但不走对话接口，各有专用路由，请求体原样透传给上游：

| 模型类型 | 路由 | 示例模型 |
| --- | --- | --- |
| Embedding | `POST /v1/embeddings` | `text-embedding-3-small` |
| 决策 | `POST /v1/decisions` | `gpt-6-luna-decisions` |
| 决策 | `POST /v1/systemone` | `microsoft-decision-1-1` |

```bash
curl http://127.0.0.1:8088/v1/embeddings \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"text-embedding-3-small","input":["hello"],"dimensions":256}'
```

`input` 传字符串或数组均可。用量照常计入门户统计。

两个决策接口的**请求格式不同**，不能混用：

**`/v1/decisions`（`gpt-6-luna-decisions`）**：`input` 是文本，`questions` 是**数组**，
每项需要 `type`、`name`、`instructions`：

```bash
curl http://127.0.0.1:8088/v1/decisions \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-6-luna-decisions","input":"I am furious, the build broke again!",
       "questions":[{"type":"predicate","name":"angry","instructions":"Is the author angry?"}]}'
# → {"answers":[{"type":"predicate","name":"angry","probability":1.0}], "usage":{...}}
```

**`/v1/systemone`（`microsoft-decision-1-1`）**：输入字段叫 `state`（文本或 JSON 对象），
`questions` 是**以问题名为 key 的对象**，`type` 取 `noul`（是/否概率）、`choice`（单选）、
`score`（有序打分）。格式与 [微软官方文档](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/use-foundry-models-microsoft-decision) 一致：

```bash
curl http://127.0.0.1:8088/v1/systemone \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"microsoft-decision-1-1",
       "state":"Checkout is down again. This is my third request.",
       "questions":{
         "team":{"type":"choice","instructions":"Which team should handle this?",
                 "criteria":{"billing":"Charges and refunds","engineering":"Bugs and outages","support":"How-to questions"}},
         "severity":{"type":"score","instructions":"How severe is this?","criteria":["Cosmetic","Minor","Major","Critical"]},
         "repeat_contact":{"type":"noul","instructions":"Has the customer contacted support before?"}}}'
# → {"answers":{"team":{"choice":"engineering",...},"severity":{"score":2.83,...},"repeat_contact":{"noul":0.99}}, "usage":{...}}
```

> **计费说明**：embedding 与两个决策接口的上游响应**不带** `copilot_usage`，网关照常记录 token
> 用量，但不把它们计入「配额请求」，等价成本默认为 0（可在价格表里为这些模型设置单价）。

### 图片生成（Copilot 图片模型）

图片接口直接使用 Copilot 上游的图片模型，**无需任何额外配置**：

- `POST /v1/images/generations`：文生图（JSON）
- `POST /v1/images/edits`：图生图 / 局部重绘（`multipart/form-data`，上传 `image`、可选 `mask`，加上 `prompt` 等字段）

```bash
curl http://127.0.0.1:8088/v1/images/generations \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-image-2.5-flare","prompt":"a tiny red cube on white","size":"1024x1024"}'
```

- **模型**：必须是上游列为图片模型的 ID，即门户「模型」页中类型为 `image` 的模型（如
  `gpt-image-2.5-flare`）。不传 `model`，或传了非图片模型，网关直接返回 `400` 并说明原因。
- **参数与返回**：请求体原样透传给上游，可用参数以上游为准；返回 base64（`data[].b64_json`），
  用量照常计入门户统计。

### curl 自测

```bash
curl http://127.0.0.1:8088/v1/chat/completions \
  -H "Authorization: Bearer <门户生成的 key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4.1","messages":[{"role":"user","content":"say ok"}]}'
```

> 关闭客户端鉴权时可去掉 `Authorization` 头。

---

## 📊 用量与费用

门户「用量统计」展示请求数、输入/输出 token、按模型与按天的明细，并给出**预估费用**。

- 费用按「设置 → 模型单价」里的单价表（美元 / 百万 token）换算，默认值取自 Anthropic
  官方公开定价，可自行编辑。
- 流式请求若后端未返回 `prompt_tokens`，网关会用本地估算兜底，并在记录上标注「估算」。
- 由于走的是 Copilot 包月订阅，费用栏是「等价 API 成本」参考，**并非真实扣费**。

---

## ☁️ 部署到 Azure（可选）

`infra/` 提供一套 Terraform，**一条 `terraform apply` 即可**完成「创建专属 ACR →
在云端构建镜像（`az acr build`，无需本地 docker）→ 部署到 Azure Container Apps」：

- 自动新建一个 Basic SKU 的 ACR（随机后缀命名，规避全球唯一名冲突）
- 镜像 tag 由源码（`hub/` + `Dockerfile` + `requirements.txt`）内容哈希自动生成：
  **改了代码再 `apply` 就会自动重建并滚动出新 revision**，不动代码则 apply 幂等、不重复构建
- 用 user-assigned identity 从该 ACR 拉镜像（无需 admin 凭据）
- 自动新建一个 Standard LRS 存储账户 + file share（随机后缀命名），Azure Files 挂载到
  `/data` 持久化 SQLite；挂载用 `nobrl` 选项关闭 SMB 字节范围锁（否则全新 share 上首次建库
  会报 `database is locked`）
- 单副本，Azure Files 使用 `HUB_DB_JOURNAL_MODE=TRUNCATE`，**切勿多副本或在 SMB 上启用 WAL**
- 资源组在创建时即打上 `SecurityControl = Ignore` 标签

### 前置条件

**无需任何前置 Azure 资源** —— 资源组、ACR、镜像、存储账户、file share 全部由 Terraform
自动创建。SQLite 数据库与表结构由应用启动时（`store.py` 的 `init_db()`）自动建立。

只需具备：Azure CLI 已 `az login`，且对目标订阅有创建资源的权限（建资源组 + 角色分配，
需 Owner 或 Contributor+User Access Administrator）。

### 部署

```bash
cd infra
terraform init
terraform apply
```

`terraform.tfvars` 里**没有必填变量** —— 所有变量都有默认值（资源组名、区域、ACR/存储名、
镜像名/tag…）。如需自定义，复制 `terraform.tfvars.example` 后覆盖即可。

### 可选 Private Endpoint

支持通过配置启用 Azure Files Private Endpoint。在本地 `terraform.tfvars` 中设置：

```hcl
private_storage = true
```

启用后自动创建 VNet、子网、Azure Files 私有端点和私有 DNS，并关闭存储公网访问。
默认 `false`，不创建上述私网资源。此配置仅控制存储访问，应用入口仍为公网 HTTPS。

已有环境切换网络模式可能需要重建并改变应用域名，应用前应检查 `terraform plan`。
可通过 `environment_name` 指定替代环境名；`consumption_workload_profile` 可在无 VNet
时显式启用内置 Consumption profile，完整参数见下表。

### 可选 Managed Identity 存储认证

Azure Files SMB 挂载默认使用存储 key；可显式启用托管身份认证预览功能：

```hcl
storage_managed_identity = true
```

启用后为 Container Apps **环境**绑定现有用户分配身份，授予存储账号范围的
`Storage File Data SMB MI Admin` 角色，配置 SMB OAuth 和 Kerberos，并使用独立的
身份认证挂载定义，不传入存储 key。存储 key 认证和 local users 将关闭；原 key
挂载定义保留但不用于应用，便于受控回退。`private_storage` 独立控制网络访问方式。

此功能使用 AzAPI 和预览 API，需目标 Azure 环境支持，并等待 RBAC 权限传播。
通过 Azure CLI 部署时先选择与目标订阅对应的已登录账号，避免多账号缓存选错身份。
身份模式会在启动前验证实际挂载以及已有数据库；挂载缺失、空库或缺表时阻止应用启动，
不会自动覆盖或初始化异常的已有数据库。切换前先只读验证原共享，并检查部署计划。

SMB 身份挂载用 token 换取 Kerberos 票据时走存储账号的**公网 endpoint**，不经过私有端点，
因此该模式下即使 `private_storage = true` 也会保持存储公网访问开启（shared key 已关闭，
只有获得 RBAC 授权的 Entra 身份可访问）。若订阅策略会关闭存储公网访问，改用下面的 NFS。

### 可选 NFS 存储

```hcl
private_storage  = true
storage_protocol = "NFS"
```

另建一个 Premium SSD（provisioned v2，32 GiB）`FileStorage` 账号和 NFS share，通过私有端点
挂载到 `/data`。NFS 不使用存储 key、token 或 Kerberos，仅靠网络隔离，存储账号**公网访问始终
关闭**，不受「禁用 shared key / 关闭公网」类策略影响。最低配置含 3,000 IOPS 与 100 MiB/s，
约 $4/月（另加私有端点费用）。必须同时启用 `private_storage`。

- NFS 的文件锁由服务端真实执行（SMB 下靠 `nobrl` 关闭）；Container Apps 不传递 NFS
  挂载参数，每次 SQLite 读事务都是一次网络往返（实测读约 25 ms、写约 80 ms）。
- share 设为 `NoRootSquash`（容器以 root 运行），文件服务关闭 NFS 传输加密要求
  （Container Apps 不支持），账号其余流量仍强制 HTTPS。
- 同样会在启动前用 init container 验证挂载与已有数据库。
- 切换协议不会迁移数据：新 share 是空的。先 `-target` 创建 NFS 资源，停掉应用后把
  `hub.db` 用 SQLite backup 拷到新 share 并核对，再完整 `apply` 切换 volume。原 SMB
  账号保留（公网重新关闭），改回 `storage_protocol = "SMB"` 即可回退到切换时的数据。

> **存储说明**：存储账户与 file share 都在应用所在资源组内由 Terraform 创建（不再依赖外部
> 存储账户 / connection string）。`*.tfstate` 含敏感信息，已被 `.gitignore` 排除，**切勿提交**。

### 可配置变量

所有变量定义在 `infra/variables.tf`（`default` 即默认值）。**全部变量都有默认值**，
按需在 `terraform.tfvars` 覆盖，或用 `terraform apply -var="名=值"` 临时覆盖。
**优先级**：`tfvars` / `-var` > `variables.tf` 的 `default`。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `resource_group_name` | `gitmodel-rg` | 新建的资源组名 |
| `private_storage` | `false` | 自定义 VNet、Azure Files 私有端点及关闭存储公网访问 |
| `storage_managed_identity` | `false` | 预览版环境级身份认证 SMB 挂载，关闭 key 认证并启用挂载启动检查 |
| `storage_protocol` | `SMB` | `/data` 使用的 Azure Files 协议；`NFS` 为 Premium SSD、无 key、仅私有端点，需 `private_storage` |
| `consumption_workload_profile` | `false` | 无需 VNet，显式配置内置 Consumption profile；私网模式也会启用该 profile |
| `environment_name` | `null` | 可选环境名，默认 `${prefix}-env`；替换网络环境时可指定新名称 |
| `location` | `centralus` | Azure 区域 |
| `prefix` | `gitmodel` | 资源名前缀（身份 / 环境 / App / ACR 名都基于它）|
| `image_name` | `gitmodel` | 镜像仓库名（tag 由源码哈希自动生成）|
| `file_share_name` | `gitmodel-data` | 挂载的 Azure Files share 名 |
| `container_port` | `8088` | 容器内监听端口 |
| `require_auth` | `true` | `HUB_REQUIRE_AUTH`，公网暴露时务必保持 |
| `login_max_fails` | `5` | 登录失败锁定阈值（`0` 关闭限流）|
| `login_lock_seconds` | `900` | 锁定时长（秒）|
| `cpu` | `0.5` | 每副本 vCPU |
| `memory` | `1Gi` | 每副本内存（需与 `cpu` 匹配）|

部分资源名在 `main.tf` 中由 `prefix` 拼接而成：

| 资源 | 命名规则 | 示例 |
| --- | --- | --- |
| 资源组 | `var.resource_group_name` | `gitmodel-rg` |
| ACR | `${prefix}` + 随机 8 位后缀 | `exampleacr12345678` |
| 托管身份 | `${prefix}-id` | `gitmodel-id` |
| Container 环境 | `${prefix}-env` | `gitmodel-env` |
| Container App | `${prefix}-hub` | `gitmodel-hub` |

> ⚠️ **改名会触发重建**：`resource_group_name`、`prefix` 等是资源身份的一部分，
> 部署后再修改会让 Terraform **销毁旧资源并重建**。这类名字请在**首次部署前**定好。

> **公网暴露注意**：`ingress.external_enabled = true` 会把服务挂到公网。务必
> ① 立即修改后台默认密码；② 保持 `HUB_REQUIRE_AUTH=true`；③ 视情况调低
> `login_max_fails`。`terraform.tfvars` 与 `*.tfstate` 含敏感信息，已被 `.gitignore` 排除，**切勿提交**。

---

## 📁 项目结构

```
hub/
  __main__.py           # python -m hub 入口
  config.py             # 环境变量配置
  store.py              # SQLite：oauth token / api keys / usage / 价格表
  copilot_client.py     # Copilot 异步客户端 + Device Flow 鉴权
  anthropic_adapter.py  # Anthropic <-> OpenAI 翻译（流式 / 工具 / 图片 / 模型别名）
  server.py             # FastAPI 应用与所有端点（含登录限流）
  static/index.html     # Web 门户（单文件）
infra/                  # Terraform：Azure Container Apps 部署
Dockerfile
docker-compose.yml
```

---

## 📜 许可

仅供个人学习研究，使用风险自负。
