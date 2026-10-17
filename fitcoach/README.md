# 动知 FitCoach v7

本机中文健身应用，沿用原来的侧栏导航、绿色配色、训练、动作库、饮食与我的记录。使用现有Conda环境，无需新增依赖。

## 启动

双击 `start_fitcoach.cmd`，或：

```bat
conda activate fitcoach
cd /d C:\Users\Lenovo\Desktop\x\fitcoach
python -m streamlit run app.py
```

本轮独立预览：[健身房](http://127.0.0.1:8508/?profile=v7-gym)、[徒手](http://127.0.0.1:8508/?profile=v7-home)、[推拉腿](http://127.0.0.1:8508/?profile=v7-ppl)。预览使用 `data/preview_v7.db`，正常启动使用 `data/fitcoach.db`，原记录保留。

## 使用流程

1. **训练**：双列动作卡片。开始训练并确认热身，点击卡片下方的组数格子即可记录完成，格子变绿，再次点击可撤销；不再提供重量和次数填写入口；支持修改、暂停、替换和跳过。教学及视频按需展开，完成一组后自动开始右下角休息计时，页面底部可直接结束训练。
2. **饮食**：上传或拍摄餐食照片，补充分量，AI识别食物及热量范围。确认并修改后保存；也可手动记录或换算营养标签。每日目标、已记录和剩余自动汇总。
3. **记录**：按日期切换训练、饮食和体重。训练详情显示实际完成组；饮食误删可以恢复。体重使用实测数据，持续记录后显示均值趋势。
4. **偏好与设置**：通过原侧栏入口编辑和切换档案，配置AI服务、导出数据。普通使用无需自己填写Key，前提是维护者已配置项目服务。

训练仍按照目标、经验、实际器材、时间与恢复进行编排，相关规则见 [v6训练说明](docs/RELEASE_V6.md)。未填写的实际次数和重量不会被补造，不根据缺失记录自动加量。

## AI配置

文字教练使用 `.env.example` 中的 `FITCOACH_AI_*` 配置，保留训练建议预览、采用和教练对话。

拍照识别使用支持图片的模型，默认阿里云百炼：

```dotenv
FITCOACH_VISION_PROVIDER=dashscope
FITCOACH_VISION_API_KEY=填写自己的百炼Key
FITCOACH_VISION_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
FITCOACH_VISION_MODEL=qwen-vl-plus
```

把配置加入项目 `.env` 后重启。不同地域/工作空间按平台控制台修改地址。个人服务在「偏好与设置」的教练服务、拍照识别服务中分别配置，Key仅保留当前会话。不能把不支持图片的文字模型用于照片识别。

当前项目未配置图片Key，真实照片识别质量尚未验证。测试中的模型响应为模拟。照片只在当前会话和主动识别请求中处理，原图和Key不写数据库或数据导出。图片结果是份量及热量估算，不是食品成分检测。

## 开发入口与验证

- `coach/training_screen.py`：双列卡片、小格子完成记录、暂停与结束。
- `coach/nutrition_screen.py`、`coach/food_vision.py`：拍照、图片请求、结果校验、确认保存。
- `coach/records_screen.py`：日期记录和体重趋势。
- `coach/ui.py`、`coach/vision_settings.py`：档案和服务设置。
- `coach/programming_v6.py`、`coach/catalog_v6.py`：训练规则、器材、肌群及中文视频来源。
- `coach/training.py`、`coach/storage.py`：逐组记录、版本约束与本地持久化。

```bat
python -m unittest discover -s tests -v
python scripts/check_environment.py
python scripts/prepare_preview_v7.py
```

测试覆盖9,072种编排条件组合及真实Streamlit交互。最新字体、动作提示、视频筛选、个人计划解读和编排更新见 [v8修订说明](docs/REFINEMENT_V8.md)。全部6个页面和姿态模型基础推理此前已通过临时数据库检查。

完整使用流程、图片服务配置及验证边界见 [v7说明](docs/RELEASE_V7.md)。本项目用于本机课程演示，尚无公网账户认证及长期训练效果评测。外部视频使用原站入口，不保证每个网络环境均能播放；二维动作观测不能认证肌肉发力。
