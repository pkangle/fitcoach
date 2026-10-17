# AI 服务归属与切换

默认模式是「项目提供的 AI」。部署者在服务器 `.env` 中配置服务和密钥，普通用户打开应用即可使用，无需申请或填写 Key。项目尚未配置时，界面明确提示管理员配置，基础训练功能仍可使用。

用户可以切换到「我的 AI」，选择 DeepSeek、阿里云百炼（北京）、硅基流动或自定义 OpenAI 兼容服务，填写自己的 Key、模型和 HTTPS Base URL。切换后，所有 AI 能力都使用该个人配置，包括计划编排、教练对话、动作讲解、饮食建议和训练复盘。个人配置不完整或请求失败时，保留本地结果，**不会偷偷改用项目密钥**。用户也可以明确选择「本地基础模式」，停止模型调用。

## 项目管理员配置

复制 `.env.example` 为 `.env`，填写：

```dotenv
FITCOACH_AI_PROVIDER=deepseek
FITCOACH_AI_API_KEY=由项目管理员填写
FITCOACH_AI_BASE_URL=https://api.deepseek.com
FITCOACH_AI_MODEL=deepseek-flash
```

不把 `.env` 提交到代码仓库。旧的 `DEEPSEEK_API_KEY` 和 `DEEPSEEK_MODEL` 仍支持；新字段优先，而且旧 DeepSeek Key 不会用于其他服务。更改 `.env` 后重新启动应用。

其他已核对的预设：

| 服务 | Base URL | 示例模型 |
| --- | --- | --- |
| DeepSeek | `https://api.deepseek.com` | `deepseek-flash` |
| 阿里云百炼（北京） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| 硅基流动（中国） | `https://api.siliconflow.cn/v1` | `deepseek-ai/DeepSeek-V3.2` |

百炼现有 DashScope 地址仍可用，生产部署推荐控制台提供的业务空间专属北京地址，例如 `https://实际业务空间ID.cn-beijing.maas.aliyuncs.com/compatible-mode/v1`。Key 的地域、计费方案必须和地址匹配；此项目使用按量付费模型 API，不使用 Coding Plan 或 Token Plan 端点。可在个人配置中编辑地址，或由管理员设置 `FITCOACH_AI_BASE_URL`。

截至 2026-10-16，预设和示例来自官方资料：[DeepSeek 首次调用](https://api-docs.deepseek.com/)、[百炼 Base URL 总览](https://help.aliyun.com/zh/model-studio/base-url)、[百炼首次调用](https://help.aliyun.com/zh/model-studio/first-api-call-to-qwen)、[硅基流动文本生成](https://docs.siliconflow.cn/docs/userguide/capabilities/text-generation)。模型可用性与账号权限仍需用实际 Key 测试。

## 配置与调用边界

- `initialize_ai_session(state)` 初始化 `ai_mode`、`ai_provider`、`ai_key`、`ai_model`、`ai_base_url`；默认模式为 `project`。旧版已填写的个人 Key 会迁移成 `byok`。
- `activate_ai_session(state)` 在每次页面 rerun 后设置当前 `ContextVar` 配置，并同步 `ai_enabled`。原有模型函数签名保持兼容。当前会话模式优先于旧调用中传入的 Key 和模型参数。
- `ai_status(state)` 仅返回 `configured/enabled/label/mode/provider/model`；不含密钥、Base URL 或异常响应。
- `PROVIDERS` 提供 `label/base_url/model` 预设；`validate_config(provider,api_key,base_url,model)` 返回可显示的错误列表，不回显输入。
- 没有激活会话的脚本和测试，可以继续给旧模型函数显式传入 DeepSeek Key，或者使用服务端项目配置。

项目 Key 只在服务端读取，不复制到浏览器会话字段；个人 Key 只放在 Streamlit 当前会话，不写入 SQLite、用户 JSON 导出或历史消息。`ContextVar` 使不同用户的个人配置互相隔离；不能用进程级全局变量保存当前用户 Key。

请求只访问已选择的 HTTPS 接口，拒绝 URL 中的账号、查询参数、占位符和本机/内网 IP。认证头使用 `unredirected_headers`，urllib 重定向时不会复制；不同源的重定向响应不采纳。错误消息只显示 HTTP 状态码或固定文字，不显示异常详情、密钥或服务端正文。

模型接收本次任务所需的文本和训练摘要。更换个人服务后，这些内容会发送给所选服务；上传的完整视频和数据库文件不随普通文本任务上传。

本轮使用 mock 验证项目默认、个人切换、离线模式、上下文隔离、服务路由、重定向和异常处理。未提供真实 Key，因此不声称已经完成线上模型调用或账号可用性测试。
