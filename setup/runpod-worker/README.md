# 映帧云显卡 Worker（RunPod Serverless）
这是待部署的 GPU Worker 模板，不代表已创建实例。未构建或上传 Docker 镜像，未租用显卡。
1. 用户自己在 RunPod 控制台选 GPU、地区、价格和存储；先用 Serverless 队列端点，最小活动 Worker 数设为 0（注意存储等成本可能仍产生）。
2. 使用此目录构建 Docker 镜像，并按 RunPod 官方自定义 Worker 流程发布到用户自己的私有镜像仓库。Dockerfile 固定原版 SD.cpp release；首次构建需在有 CUDA 的环境验证 CLI 和依赖。
3. 将本地 models 文件夹中所需的权重文件（不包括客户作品或密钥）准备到该端点的挂载卷 /runpod-volume/models。核验 setup/manifest.json 中的哈希与模型许可证。
4. 创建队列式 Serverless Endpoint 后获取端点 ID、API Key。映帧「接口与云端」只在主机保存密钥，勾选手动计费；逐次确认才发任务。
5. 首次使用短的无私人素材测试，先核对 GPU/存储/冷启动与计费。使用 RunPod 任务 ID 查询状态。完成后按需要关闭端点或确保缩容。控制台显示成功后再确认本机预览。
官方文档：https://docs.runpod.io/serverless/overview 和 https://docs.runpod.io/serverless/workers/handler-functions
本机测试只模拟队列和媒体，不验证 GPU 可用性、真机速度、真实账号权限或计费。