# AutoDL 映帧 Worker
未租用实例。用户先登录 AutoDL，选择 RTX 4090 24GB 或其他合适的显卡，按需付费。确认实例启动、显存及价格后再部署。
1. 在 GPU 实例上准备 Linux CUDA、FFmpeg、对应 CUDA 的 stable-diffusion.cpp 400a530 CLI（路径 /opt/sd/sd-cli）及 Python 3。原项目 setup/runpod-worker/Dockerfile 可参考其编译配置；不要求安装 RunPod SDK。
2. 上传此目录和经模型许可的 weights，模型文件需放入此目录的 models/，同本地文件名；按原 setup/manifest.json 核验。
3. 在云实例目录创建长随机访问密钥：先执行 python3 -c "import secrets; print(secrets.token_urlsafe(32))"，将生成值仅保存于你自己的配置。配置环境变量 LUMAFRAME_WORKER_KEY，运行 python3 worker.py。可用 screen/tmux 托管。Worker 只监听 127.0.0.1:8797。
4. 在 Windows 终端用控制台提供的实际 SSH 登录指令，加入 -N -L 127.0.0.1:8797:127.0.0.1:8797。例如 ssh -N -L 127.0.0.1:8797:127.0.0.1:8797 -p <实际端口> root@<实际主机>；不要复制示例主机。核验主机指纹，不开放公网 API 端口。
5. 回到映帧「接口与云端」，把访问密钥填入 AutoDL Worker，手动开启计费并确认每次生成。只使用 SSH 隧道，本机不能自动开机或租卡。
6. 完成后关掉租用实例以免继续计费。终止本机等待不等于云端停止。
本目录只做了协议模拟测试；真实 GPU、CLI 构建、模型下载与计费需要实际租赁后确认。
官方 SSH 说明：https://www.autodl.com/docs/ssh/