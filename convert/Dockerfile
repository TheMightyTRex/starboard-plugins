# Convert: FFmpeg from Alpine, and Netflix's VMAF tool built from its 3.0.0 source (checked by SHA-256), because
# neither Alpine's nor Debian's FFmpeg has the libvmaf filter. FFmpeg decodes each file into a pipe and the tool scores
# them, so FFmpeg itself is not rebuilt.
FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS vmaf
RUN apk add --no-cache build-base meson ninja nasm xxd curl
WORKDIR /src
RUN curl -fsSL -o vmaf.tar.gz https://github.com/Netflix/vmaf/archive/refs/tags/v3.0.0.tar.gz \
 && echo "7178c4833639e6b989ecae73131d02f70735fdb3fc2c7d84bc36c9c3461d93b1  vmaf.tar.gz" | sha256sum -c - \
 && tar -xzf vmaf.tar.gz \
 && meson setup build vmaf-3.0.0/libvmaf --buildtype=release --default-library=static -Denable_tests=false \
      -Denable_docs=false -Dbuilt_in_models=true -Denable_float=false \
 && ninja -C build tools/vmaf \
 && strip build/tools/vmaf

FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b
# Every package of the base image takes Alpine's fixed version at build (as Starboard does).
RUN apk upgrade --no-cache && apk add --no-cache ffmpeg
COPY --from=vmaf /src/build/tools/vmaf /usr/local/bin/vmaf
WORKDIR /app
COPY sbplugin.py app.py /app/
# The Python modules the app imports, compiled once here: the container's file system is read only, so otherwise
# every start compiles them again.
RUN python3 -c "import modulefinder, py_compile, sys; f = modulefinder.ModuleFinder(path=['/app'] + sys.path); [f.run_script(p) for p in sys.argv[1:]]; [py_compile.compile(m.__file__, doraise=True) for m in f.modules.values() if (m.__file__ or '').endswith('.py')]" /app/app.py \
 && vmaf --version
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
CMD ["python3", "/app/app.py"]
