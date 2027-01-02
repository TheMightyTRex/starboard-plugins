# Create your own radio station: Python's standard library, FFmpeg for the sound and eSpeak NG for the spoken words, and the
# page's files from the TRex Design System (_shared/).
# docker build --build-context shared=_shared radio-station
FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b
RUN apk upgrade --no-cache && apk add --no-cache ffmpeg espeak-ng
WORKDIR /app
COPY sbplugin.py app.py setup_api.py config.py roots.py library.py shows.py blocks.py planner.py render.py engine.py safepath.py speak.py voices.py weather.py tfl.py example_pack.py page.py /app/
COPY --from=shared ds-tokens.css ds-components.css theme.js /app/
RUN python3 -c "import modulefinder, py_compile, sys; f = modulefinder.ModuleFinder(path=['/app'] + sys.path); [f.run_script(p) for p in sys.argv[1:]]; [py_compile.compile(m.__file__, doraise=True) for m in f.modules.values() if (m.__file__ or '').endswith('.py')]" /app/app.py
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
CMD ["python3", "/app/app.py"]
