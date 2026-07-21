# 隐私说明

AI Focus Assistant 是本地运行的 Windows 专注辅助工具。

## 会处理的数据

- 当前任务目标、活动应用名和窗口标题会发送至用户配置的 DeepSeek API，用于判断窗口是否与任务相关。
- 开启“视线与动作检测”后，摄像头画面仅在本机通过 MediaPipe 处理。视频帧不会上传到 DeepSeek、项目作者或其他服务器。
- 本地后端只接收视觉状态，例如“朝向屏幕”“视线偏离”或“未检测到人脸”。
- 可选历史记录只保存时间、应用名、判断状态和评分，不保存窗口标题、任务文本或摄像头画面。

## API 密钥

DeepSeek API 密钥使用 Windows DPAPI 加密，并保存在当前 Windows 用户的：

```text
%LOCALAPPDATA%\AIFocusAssistant\credentials.dat
```

密钥不会包含在程序状态接口、日志、源码或发布的可执行文件中。

## 网络访问

除调用 DeepSeek 官方 HTTPS API 外，程序后端仅绑定 `127.0.0.1`，不接受局域网连接。MediaPipe 模型随程序提供，不需要运行时从外部下载。

## 删除本地数据

退出程序后，删除 `%LOCALAPPDATA%\AIFocusAssistant` 即可清除密钥、设置、历史记录和 WebView2 本地存储。
