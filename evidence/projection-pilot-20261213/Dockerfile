FROM gcc:14-bookworm@sha256:5e927c284bf55a7dc796262e311a0703344f62f41f5621eb56843111b1d37e15
RUN useradd -m agent
WORKDIR /repo
COPY upstream.pack /tmp/base.pack
RUN git init -q && git index-pack --stdin </tmp/base.pack && git update-ref HEAD 8519b8381f3c741ad1421f88237b1deda0b11412 && echo 8519b8381f3c741ad1421f88237b1deda0b11412 >.git/shallow && git reset --hard HEAD && test "$(git rev-parse HEAD)" = 8519b8381f3c741ad1421f88237b1deda0b11412 && test "$(git rev-parse 'HEAD^{tree}')" = b2b54358d63493c3ea3d3e3c32719e8172c7035a && test -z "$(git status --porcelain)" && chown -R agent:agent /repo
RUN g++ -std=c++17 -Iinclude -c src/lib_json/*.cpp && g++ -std=c++17 -Iinclude *.o src/test_lib_json/*.cpp -o /tmp/regress && /tmp/regress 2>&1|tail -1 |grep '127 tests passed'
USER agent
