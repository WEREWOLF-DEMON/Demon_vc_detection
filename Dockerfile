# Stage 1: TinyASR (Rust) build karo
FROM rust:1-slim-bookworm AS asr
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
# Commit fix rakha hai kyunki TinyASR ka C API badalta rehta hai
RUN git init -q . \
    && git fetch -q --depth 1 https://github.com/dkaraush/tinyasr.git 39021c5372df3d311c9968583c60331e03ab097b \
    && git checkout -q FETCH_HEAD
RUN cargo build --release --features c-api
COPY asr_shim.c .
RUN mkdir /asr \
    && gcc -O2 -fPIC -shared -Iinclude asr_shim.c target/release/libtinyasr.a \
       -o /asr/libasr.so -lpthread -ldl -lm \
    && for f in models/*.tzf.gz models/silero_vad.onnx.gz models/tinylid.bin.gz; do \
       gunzip -c "$f" > "/asr/$(basename "$f" .gz)"; done

# Stage 2: bot
FROM python:3.12-slim-bookworm
ARG WITH_AI=false
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$WITH_AI" = "true" ]; then \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir transformers; fi
COPY . .
COPY --from=asr /asr ./asr
# Kai bhashaon ki gaali list (LDNOOBW, CC BY 4.0)
RUN python get_words.py
# build_asr_map ko config chahiye, isliye sirf is step ke liye dummy values
RUN API_ID=1 API_HASH=x BOT_TOKEN=x OWNER_ID=1 STRING_SESSION=x python build_asr_map.py
CMD ["python", "-u", "main.py"]
