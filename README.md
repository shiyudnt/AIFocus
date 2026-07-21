# AI Focus Assistant

Windows 本地专注助手。Python 后端读取当前活动窗口，React + Material UI v7 前端展示会话状态，DeepSeek `deepseek-v4-flash` 负责判断窗口内容是否与当前目标相关。

<p align="center">
  <img src="docs/images/focus-overview-dark.png" alt="AI Focus Assistant 专注会话界面" width="100%">
</p>

## 界面预览

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/settings-dark.png" alt="AI Focus Assistant 深色设置界面">
      <br><sub>深色模式</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/settings-light.png" alt="AI Focus Assistant 浅色设置界面">
      <br><sub>浅色模式</sub>
    </td>
  </tr>
</table>

## 运行

直接双击：

```text
dist\AI Focus Assistant.exe
```

可执行文件会启动独立的 WebView2 桌面窗口，不打开浏览器、不显示终端。要求 Windows 10/11 和 Microsoft Edge WebView2 Runtime（Windows 11 默认包含）。运行打包版不需要安装 Python 或 Node.js。

源码运行要求 Python 3.10 或更高版本，并安装 `requirements-desktop.txt`：

```powershell
.\run.ps1
```

也可以直接运行：

```powershell
python -m focus_assistant
```

桌面程序在随机本机端口启动内置后端，端口不会暴露到局域网。仅在前端调试时可运行 `python -m focus_assistant.app --no-browser`，固定使用 `http://127.0.0.1:8765`。

## 使用流程

1. 打开左侧“设置”。
2. 输入 DeepSeek API 密钥并点击“保存并检查”。
3. 程序使用 Windows DPAPI 加密保存密钥，并检查固定模型 `deepseek-v4-flash`。
4. 返回“专注”，填写本次目标、时长和提醒阈值。
5. 点击“开始专注”。

“设置”中的“视线与动作检测”默认关闭。手动开启后，桌面窗口会请求摄像头权限，并在本机使用 MediaPipe 检测人脸朝向、视线偏离和离开座位。摄像头帧不会上传或写入历史记录；只有检测状态会发送给本机后端。持续偏离至少 5 秒才会开始累计分心，过期信号不会影响会话。

API 密钥不会写入 JSON，不会由状态接口返回，也不会在页面重新显示。加密凭据保存在：

```text
%LOCALAPPDATA%\AIFocusAssistant\credentials.dat
```

## 判断边界

任务相关性完全由 DeepSeek 判断，输入只有：

- 本次目标
- 当前应用名
- 当前窗口标题

程序没有相关关键词、分心关键词或任务细节字段，也不会使用关键词规则覆盖模型结果。系统空闲状态是独立的操作系统信号，不属于语义判断。

模型返回三个互斥状态：

- `related`：专注
- `unrelated`：可能分心
- `uncertain`：待判断

网络失败、模型错误或证据不足时保持“待判断”，不会猜测为专注。

无关窗口和视觉偏离使用统一的 5 秒缓冲：前 5 秒不累计分心、不降低评分，也不立即清空连续专注；超过 5 秒后只累计超出的时间。打开 AI Focus Assistant 自身页面会记为专注，方便查看统计而不打断连续专注。

## 前端

前端使用 React、TypeScript 和 Material UI v7，包含两个独立页面：

- 专注：会话控制、专注评分、连续专注、累计专注、累计分心、总时长和当前窗口判断。
- 设置：加密保存 API 密钥、检查固定模型状态、手动开启本地视线与动作检测，以及切换持久化的深色模式。

构建前端：

```powershell
cd frontend
npm install --cache ..\.npm-cache
npm run build
```

构建单文件桌面程序：

```powershell
python -m pip install -r requirements-desktop.txt
.\build-desktop.ps1
```

输出位于 `dist\AI Focus Assistant.exe`。

## 测试

```powershell
.\test.ps1
```

历史记录只保存时间、应用名、状态和评分，不保存窗口标题。
