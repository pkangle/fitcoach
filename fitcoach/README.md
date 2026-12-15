# 动知 FitCoach · 课程交付版

本机中文健身应用，沿用原来的侧栏导航、绿色配色、训练、动作库、饮食与我的记录。使用现有Conda环境，无需新增依赖。最新的动作提问、中文视频和档案交互见 [本轮修订说明](docs/COACH_DIALOG_V9.md)。

## 启动

从仓库根目录进入 `fitcoach/` 并运行以下命令。首次运行先创建 Conda 环境：

```sh
cd fitcoach
conda env create -f environment.yml
conda activate fitcoach
python -m streamlit run app.py
```

已有同名环境时，直接激活并按需安装 `requirements.txt` 中的依赖。[项目说明 PDF](docs/FitCoach-Project-Overview.pdf) 汇总了整体功能与技术实现。

正常启动使用 `data/fitcoach.db`。打开应用后从账号选择页进入已有档案或创建新档案。此版本的账号是本机档案，没有密码验证。

## 使用流程

1. **训练**：双列动作卡片。开始训练并确认热身，点击卡片下方的组数格子即可记录完成，格子变绿，再次点击可撤销；不再提供重量和次数填写入口；支持修改、暂停、替换和跳过。教学及视频按需展开，完成一组后自动开始右下角休息计时，页面底部可直接结束训练。
   在动作卡片的“问教练”弹窗中可以上传 2～30 秒的 MP4/MOV 动作视频，选择动作并补充想检查的问题。程序在本机按顺序抽取画面，通过视觉模型返回观察与建议；原视频及抽帧不写入数据库，对话中只保存文字结论。
2. **饮食**：上传或拍摄餐食照片，补充分量，AI识别食物及热量范围。确认并修改后保存；也可手动记录或换算营养标签。每日目标、已记录和剩余自动汇总。
3. **记录**：按日期切换训练、饮食和体重；“趋势”显示近四个连续 7 天的训练次数、时长、完整饮食记录天数和实测体重均值。可以主动生成一次 AI 总结，数据变化后旧总结不会继续显示。训练详情显示实际完成组；饮食误删可以恢复。
4. **乒乓球**：规则科普、按水平分档的技术教学（要点、易错、练法、B 站检索入口）、器材推荐（底板 / 胶皮 / 配件，含参考价与克重）、周计划生成、多球计时器、比赛比分记录、技术打卡，以及常用术语速查。原来的视频逐分分析与动作检测都已下线。
5. **账号与设置**：账号选择页可进入已有账号或创建新账号；侧栏“设置”顶部的“编辑档案”可修改填错的姓名、身高体重、目标、训练时间及器材，原档案和记录保留。进行中的训练结束后才能修改。设置的“账号”标签可退出当前账号，随后选择其他账号。“AI 服务”页填写个人 Key、模型和接口地址。普通使用无需自己填写 Key，前提是维护者已配置项目服务。退出时清除当前会话的个人 Key，不删除训练记录。

乒乓球模块的资料出处与实现边界见 [乒乓球模块说明](docs/PINGPONG.md)。

训练仍按照目标、经验、实际器材、时间与恢复进行编排，相关规则见 [v6训练说明](docs/RELEASE_V6.md)。未填写的实际次数和重量不会被补造，不根据缺失记录自动加量。

## AI配置

项目维护者在项目根目录的 `.env` 中填写文字模型配置（可复制 `.env.example`）；只填 Key 的值，不加 `Bearer ` 前缀或引号。保存后重启 Streamlit，在“设置 → AI 服务”选择“项目提供的教练”，点击“测试当前连接”。文字教练、餐食文字估算和记录页 AI 总结共用这组配置。模型名和接口地址须与申请 Key 的平台及已开通模型一致。

```dotenv
FITCOACH_AI_PROVIDER=deepseek
FITCOACH_AI_API_KEY=在服务商控制台申请的Key
FITCOACH_AI_BASE_URL=https://api.deepseek.com
FITCOACH_AI_MODEL=服务商已开通的模型名
```

如果使用阿里云百炼，先在控制台开通服务并创建 API Key，查看 Key 所属地域及业务空间 ID。以华北2（北京）为例，把 `.env` 中的文字服务改为下列配置；`YOUR_WORKSPACE_ID` 必须替换为控制台里的真实 ID：

```dotenv
FITCOACH_AI_PROVIDER=dashscope
FITCOACH_AI_API_KEY=填写百炼APIKey
FITCOACH_AI_BASE_URL=https://YOUR_WORKSPACE_ID.cn-beijing.maas.aliyuncs.com/compatible-mode/v1
FITCOACH_AI_MODEL=qwen-plus
```

餐食拍照和动作视频检查共用视觉模型配置；视频检查目前支持百炼 Qwen3-VL。同一业务空间的 Key 有视觉模型权限时可复用：

```dotenv
FITCOACH_VISION_PROVIDER=dashscope
FITCOACH_VISION_API_KEY=填写自己的百炼Key
FITCOACH_VISION_BASE_URL=https://YOUR_WORKSPACE_ID.cn-beijing.maas.aliyuncs.com/compatible-mode/v1
FITCOACH_VISION_MODEL=qwen3-vl-plus
```

把视觉配置也加入项目 `.env` 后重启。不同地域/工作空间按平台控制台修改地址；不能直接照抄示例中的业务空间 ID。个人服务在「设置 → AI 服务」中分别配置，Key仅保留当前会话。不能把不支持视觉输入的文字模型用于照片或视频。`.env` 已由 `.gitignore` 排除，不要把真实 Key 写进 `.env.example` 或提交到代码仓库。

档案、训练、饮食和体重已经保存在运行应用的电脑上的 SQLite `data/fitcoach.db`；Key 不写入数据库。在另一台电脑单独运行项目不会自动获得这些记录；停掉应用后复制该数据库文件，才能迁移已有数据。其他电脑如果只是通过浏览器访问同一台运行中的服务器，则使用的是服务器上的同一数据库。`data/` 已被 `.gitignore` 排除，推送代码不会同步记录。当前账号选择只是区分本机档案，没有密码或公网用户隔离。若对外开放给多人使用，应先增加正式认证与按用户授权访问数据，再考虑远程数据库；不能仅靠档案 ID 实现隐私隔离。

已用程序绘制的示意图验证百炼图片接口可返回结构化热量范围；这不能代替对真实餐食照片的准确率评估。照片只在当前会话和主动识别请求中处理，原图和Key不写数据库或数据导出。图片结果是份量及热量估算，不是食品成分检测。

## 开发入口与验证

- `coach/training_screen.py`：双列卡片、小格子完成记录、暂停与结束。
- `coach/nutrition_screen.py`、`coach/food_vision.py`：拍照、图片请求、结果校验、确认保存。
- `coach/coach_dialog.py`、`coach/video_coach.py`：弹窗提问、视频抽帧与动作反馈。
- `coach/records_screen.py`：日期记录和体重趋势。
- `coach/progress_review.py`：四周训练趋势、数据完整性提示及可选 AI 总结。
- `coach/ui.py`、`coach/vision_settings.py`：档案和服务设置。
- `coach/programming_v6.py`、`coach/catalog_v6.py`：训练规则、器材、肌群及中文视频来源。
- `coach/training.py`、`coach/storage.py`：逐组记录、版本约束与本地持久化。

```bat
python -m unittest discover -s tests -v
python scripts/check_environment.py
python scripts/prepare_preview_v7.py
```

测试覆盖9,072种编排条件组合及真实Streamlit交互。字体、动作提示与编排更新的历史说明见 [v8修订说明](docs/REFINEMENT_V8.md)；其中新增的两个训练页 AI 入口已由统一的“问教练”对话框取代。全部6个页面和姿态模型基础推理此前已通过临时数据库检查。

完整使用流程、图片服务配置及验证边界见 [v7说明](docs/RELEASE_V7.md)。本项目用于本机课程演示，尚无公网账户认证及长期训练效果评测。外部视频使用原站入口，不保证每个网络环境均能播放；二维动作观测不能认证肌肉发力。
