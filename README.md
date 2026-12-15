# 动知 FitCoach

动知 FitCoach 是一个体育健康课程项目。它根据个人档案生成训练计划，支持逐组打卡、饮食记录、训练趋势和乒乓球专项练习。配置模型服务后，还可以使用文字教练、餐食照片估算和短视频动作反馈。

- [项目说明 PDF](fitcoach/docs/FitCoach-Project-Overview.pdf)：从第一次训练讲起，包含饮食记录、教练问答、乒乓球练习、实现原理和启动方法。
- [课程项目目录](fitcoach/)：完整代码、运行配置、测试和详细说明。

从仓库根目录运行以下命令：

```sh
cd fitcoach
conda env create -f environment.yml
conda activate fitcoach
python -m streamlit run app.py
```

已经有同名 Conda 环境时，可直接激活后安装 `requirements.txt` 中的依赖。在本机按 `.env.example` 配置模型服务即可启用相关 AI 功能。每日训练、手动记录及乒乓球模块可在没有模型密钥时使用。

仓库根目录保留早期原型。课程版的启动入口是 `fitcoach/app.py`。
