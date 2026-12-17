# TypeAnything 本地翻译

[English README](README.md)

在 Windows 上让 [TypeAnything](https://github.com/HRDAI/TypeAnything) 使用**完全本地**的翻译后端：

```
TypeAnything（Weasel/Rime）
        │  HTTPS /v1/chat/completions
        ▼
bridge/proxy.py  https://127.0.0.1:443
        │  HTTP
        ▼
Ollama  http://127.0.0.1:11434
        │
        ▼
qwen2.5:7b（本地 GPU / CPU）
```

运行时不需要云端翻译 API Key。TypeAnything 0.8.1 会把翻译请求发到 HTTPS 443 端口，而 Ollama 默认提供纯 HTTP 的 11434 端口，因此项目包含一个本地 HTTPS 反向代理。

## 功能

- 通过 Ollama 的 OpenAI 兼容接口 `/v1/chat/completions` 在本机完成翻译。
- 生成本地自签证书，包含 `127.0.0.1` 和 `localhost` SAN。
- 后台预热并保持模型加载（`keep_alive=-1`）。
- 可移植的 Windows 启动脚本，通过环境变量配置路径。
- 经过加固的 TypeAnything 提示词，尽量保持目标语言并避免原样复制中文。
- 桥接日志只记录请求元数据，不记录提示词和译文正文。

## 环境要求

- Windows 10/11。
- 已安装 TypeAnything 0.8.1（带 `typeanything_processor` 插件的 Rime/Weasel 版本）。
- 已安装 [Ollama](https://ollama.com/)，或通过 `OLLAMA_EXE` 指定可执行文件。
- Python 3.11+，并安装 `cryptography`。
- 已拉取的 Ollama 模型。默认 `qwen2.5:7b`（约 4.7 GB，Q4）；较小模型如 `qwen2.5:3b` 也可用，但翻译质量较低。
- 建议使用 Ollama 支持的显卡驱动；CPU 推理也可运行。

## 快速开始

### 1. 获取项目

```powershell
git clone https://github.com/sherryyang669/typeanything-local.git
cd typeanything-local
```

### 2. 安装依赖并生成证书

```powershell
python -m pip install -r requirements.txt
python bridge/make_cert.py
```

这一步生成 `data\cert.pem`、`data\key.pem`、`data\cert.cer`。`key.pem` 是私钥，应保持私密，并已被 `.gitignore` 排除。

只为当前 Windows 用户信任本地证书：

```powershell
certutil -user -addstore Root data\cert.cer
```

该证书仅用于 `127.0.0.1` 和 `localhost`。不需要时可用 `certutil -user -delstore Root "<证书指纹>"` 移除。

### 3. 启动 Ollama 并拉取模型

```powershell
ollama serve
ollama pull qwen2.5:7b
```

手动测试时可以在终端运行 `ollama serve`。Windows 上保持只运行一个 Ollama 服务；如果托盘程序已启动 Ollama，直接执行 `pull` 即可。

设置启动脚本使用的模型名：

```powershell
setx TA_LOCAL_MODEL "qwen2.5:7b"
```

可选：指定 Ollama、TypeAnything 和 Python 窗口解释器的路径：

```powershell
setx OLLAMA_EXE "C:\Path\To\ollama.exe"
setx TYPEANYTHING_DIR "C:\Path\To\TypeAnything"
setx PYTHONW "C:\Path\To\Python\pythonw.exe"
```

如果 `pyw` 已在 `PATH` 中，可以不设置 `PYTHONW`；脚本默认使用 `pyw -3`。`setx` 设置的环境变量需要重新打开终端或重新登录后才会生效。

### 4. 安装 TypeAnything 配置

先备份现有的 Rime 配置，再复制示例文件：

```powershell
$rime = "$env:APPDATA\Rime"
Copy-Item "$rime\typeanything.schema.yaml" "$rime\typeanything.schema.yaml.bak" -Force
Copy-Item "$rime\typeanything_prompts.txt" "$rime\typeanything_prompts.txt.bak" -Force
Copy-Item config\typeanything.schema.yaml "$rime\typeanything.schema.yaml" -Force
Copy-Item config\typeanything_prompts.txt "$rime\typeanything_prompts.txt" -Force
```

示例配置中的 `typeanything:` 部分：

```yaml
typeanything:
  api_key: "ollama-local"
  model: qwen2.5:7b
  host: 127.0.0.1
  path: /v1/chat/completions
  target_lang: English
  temperature: 0.2
```

示例 schema 假设 TypeAnything 的词典文件（`typeanything.dict.yaml`、`typeanything.prism.bin` 等）已经安装。如果更换模型或目标语言，修改该部分并重新部署。

### 5. 启动本地服务

```powershell
wscript.exe scripts\start-local.vbs
```

或者使用带控制台输出的脚本：

```powershell
scripts\start-local.cmd
```

启动脚本会启动 `ollama serve`、HTTPS 桥接、预热请求；设置了 `TYPEANYTHING_DIR` 时还会启动 `WeaselServer.exe`。

### 6. 重新部署并验证

```powershell
Get-Process WeaselServer -ErrorAction SilentlyContinue | Stop-Process -Force
& "$env:TYPEANYTHING_DIR\WeaselDeployer.exe" /deploy
Start-Sleep -Seconds 3
Start-Process "$env:TYPEANYTHING_DIR\WeaselServer.exe"
```

如果 WeaselDeployer 弹出了配置窗口（例如“TypeAnything方案选单设定”），确认默认选项并点击确定。没有设置 `TYPEANYTHING_DIR` 时，在 TypeAnything 安装目录执行部署器。

健康检查：

```powershell
curl.exe -k https://127.0.0.1/health
curl.exe http://127.0.0.1:11434/api/tags
```

预期结果：`/health` 返回 `{"status":"ok"}`；`/api/tags` 中能看到配置的模型。

测试本地翻译接口：

```powershell
@'
{"model":"qwen2.5:7b","messages":[{"role":"user","content":"Translate into English: 传统"}],"stream":false}
'@ | Set-Content -Encoding ASCII request.json
curl.exe -k https://127.0.0.1/v1/chat/completions -H "Content-Type: application/json" --data-binary "@request.json"
```

## 测试

集成测试使用临时回环端口和模拟 HTTP 服务，不需要 Ollama、模型、管理员权限或占用 443 端口：

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

测试覆盖：健康检查、请求转发、请求头过滤、分块请求体、日志隐私、上游不可用错误、证书生成、预热请求以及 Windows 启动脚本配置。CI 在 Python 3.11、3.12、3.13 上运行同一套测试。

## 项目结构

```
bridge/proxy.py          本地 TLS 反向代理（仅使用标准库）
bridge/make_cert.py      自签证书生成器
bridge/warmup.py         保持 Ollama 模型加载
config/                  TypeAnything schema 示例与加固提示词
scripts/start-local.vbs  无控制台 Windows 启动器
scripts/start-local.cmd  控制台启动器
tests/test_bridge.py     桥接、证书与预热集成测试
tests/test_launchers.py  Windows 启动脚本配置检查
.github/workflows/ci.yml Windows CI 测试与语法检查
requirements.txt         证书生成所需的 Python 依赖
data/                    生成的证书、私钥、日志（不提交）
```

## 配置变量

| 变量 | 默认值 | 用途 |
|---|---|---|
| `TA_LOCAL_DATA` | `<repo>\data` | 证书和日志目录 |
| `TA_LOCAL_MODEL` | `qwen2.5:7b` | 预热使用的 Ollama 模型 |
| `TA_PROXY_HOST` / `TA_PROXY_PORT` | `127.0.0.1` / `443` | HTTPS 桥接监听地址 |
| `TA_OLLAMA_HOST` / `TA_OLLAMA_PORT` | `127.0.0.1` / `11434` | Ollama 上游地址 |
| `TA_TLS_CERT` / `TA_TLS_KEY` | `data\cert.pem` / `data\key.pem` | 证书路径 |
| `OLLAMA_EXE` | `ollama` | Ollama 可执行文件 |
| `PYTHONW` | `pyw -3` | 无窗口 Python 解释器 |
| `TYPEANYTHING_DIR` | 未设置 | 包含 `WeaselServer.exe` 的目录 |

## 常见问题

- **443 端口被占用**：停止占用该端口的监听程序，或者设置 `TA_PROXY_PORT` 并同步调整 TypeAnything 期望的端口（0.8.1 固定使用 443）。
- **浏览器或 TypeAnything 报 TLS 错误**：重新运行 `certutil -user -addstore Root data\cert.cer` 并重启桥接；确认 `cert.pem` 和 `key.pem` 是同一对。
- **桥接返回 502**：检查 Ollama 是否运行以及上游地址是否正确，访问 `http://127.0.0.1:11434/api/tags`。
- **首次翻译很慢**：模型仍在加载；等待 `warmup.log` 出现 `warmup OK`，并保持 `OLLAMA_KEEP_ALIVE=-1`。
- **译文原样复制中文**：使用项目附带的加固提示词，保持较低 `temperature`，并确认 `target_lang` 为目标语言（例如 `English`）。
- **Rime 配置未生效**：停止 `WeaselServer`，运行 `WeaselDeployer /deploy`，再重新启动 `WeaselServer`。

## 相关项目、安全与许可

- TypeAnything 及其提示词、schema 使用 MIT 许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 本项目不包含 Rime/Weasel 源码或二进制；如需分发，请遵循其各自许可。
- Ollama 和 Qwen 模型有各自许可；本项目仅调用已安装的 Ollama 运行时。
- 漏洞请按 [SECURITY.md](SECURITY.md) 私密报告，不要在公开 Issue 中粘贴私钥、Token 或用户译文。
- 贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)，版本记录见 [CHANGELOG.md](CHANGELOG.md)。
- 项目使用 MIT 许可，见 [LICENSE](LICENSE)。
