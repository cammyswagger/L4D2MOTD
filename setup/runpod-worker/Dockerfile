# GPU template only: build and publish after the user selects hosting.
FROM nvidia/cuda:12.8.1-devel-ubuntu22.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 python3-pip git cmake build-essential ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --recursive --branch master-1352-400a530 --depth 1 https://github.com/leejet/stable-diffusion.cpp.git /opt/sd-src && \
    cmake -S /opt/sd-src -B /opt/sd-src/build -DSD_CUDA=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES="75;80;86;89;90" && \
    cmake --build /opt/sd-src/build --config Release -j 2 && \
    mkdir -p /opt/sd && ln -s /opt/sd-src/build/bin/sd-cli /opt/sd/sd-cli && test -x /opt/sd/sd-cli
RUN python3 -m pip install --no-cache-dir runpod
WORKDIR /opt/lumaframe
COPY engine.py handler.py ./
RUN ln -s /runpod-volume/models models
CMD ["python3","-u","handler.py"]
