# Create your own TV channel: Python's standard library, FFmpeg (it draws the on-screen logo and the cards, makes the stream,
# checks broadcast packs and makes the promos and the example pack) and
# tzdata, so times on screen and in the guide are the server's own; eSpeak NG, the voice for audio description on promos
# (0.7.0: about 6 MB more, measured 22 November 2026, 68.9 MB to 74.9 MB unpacked on amd64). Built and published by
# .github/workflows/tv-station-image.yml for amd64, arm64 and arm/v7.
# The studio's front end (Preact) is built in a stage that is not shipped: only its two static files reach the image, so
# there is no Node in it (0.23.0, DASH-699). The stage runs on the build machine, whatever the image's platform.
FROM --platform=$BUILDPLATFORM node:25-alpine@sha256:bdf2cca6fe3dabd014ea60163eca3f0f7015fbd5c7ee1b0e9ccb4ced6eb02ef4 AS studio
WORKDIR /s
COPY studio/package.json studio/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY studio/build.mjs ./
COPY studio/src ./src
RUN node build.mjs --out /out

FROM alpine:3.25@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc
# Every package takes Alpine's fixed version at build, so a fix reaches the next build with no change here.
RUN apk upgrade --no-cache && apk add --no-cache python3 ffmpeg tzdata espeak-ng
# Lottie import (0.13.3, DASH-639): Pillow and rlottie-python, pinned, from a ready-built wheel only (never built here). A platform with no
# wheel installs nothing, and the page then says Lottie files are not used in this image.
RUN apk add --no-cache py3-pillow && apk add --no-cache --virtual .pip py3-pip \
    && (pip install --no-cache-dir --break-system-packages --no-deps --only-binary=:all: --target /opt/lib rlottie-python==1.3.8 \
        || echo "No rlottie-python wheel for this platform: Lottie files are not used in this image") \
    && apk del .pip
ENV PYTHONPATH=/opt/lib
WORKDIR /app
<<<<<<< HEAD
COPY sbplugin.py app.py inherit.py model.py migrate.py studiopage.py studiopacks.py guards.py plays.py folders.py schedule.py guide.py dog.py animate.py played.py breaks.py three_d.py stream.py playback.py troubleshoot.py library.py pack.py promo.py promopick.py marks.py youtarr.py breakpreview.py example_pack.py grid.py suggest.py tv_words.py titles.py speak.py breakgrid.py filelist.py flash.py draw.py kit.py lottie.py handoff.py recipes.py overlays.py catalogue.py catalogue.json stylepage.py safepath.py sting.py styles.py pool.py trim.py credits.py musicpage.py presets.py wizard.py pack.schema.json /app/
# The design system's one copy for the plug-ins (DASH-866), from _shared/: docker build --build-context shared=_shared tv-station
COPY --from=shared ds-tokens.css ds-components.css theme.js /app/
||||||| 81cf2f8
COPY sbplugin.py app.py inherit.py model.py migrate.py studiopage.py studiopacks.py guards.py plays.py folders.py schedule.py guide.py dog.py animate.py played.py breaks.py three_d.py stream.py playback.py troubleshoot.py library.py pack.py promo.py promopick.py marks.py youtarr.py breakpreview.py example_pack.py grid.py suggest.py tv_words.py titles.py speak.py breakgrid.py filelist.py flash.py draw.py kit.py lottie.py handoff.py recipes.py overlays.py catalogue.py catalogue.json stylepage.py safepath.py sting.py styles.py pool.py trim.py credits.py musicpage.py presets.py wizard.py pack.schema.json ds-tokens.css ds-components.css /app/
=======
COPY sbplugin.py app.py inherit.py model.py migrate.py studiopage.py studiopacks.py guards.py plays.py folders.py schedule.py guide.py dog.py animate.py played.py breaks.py three_d.py stream.py playback.py troubleshoot.py library.py pack.py promo.py promopick.py marks.py youtarr.py breakpreview.py example_pack.py grid.py suggest.py tv_words.py titles.py speak.py breakgrid.py filelist.py flash.py draw.py kit.py lottie.py handoff.py recipes.py overlays.py catalogue.py catalogue.json stylepage.py safepath.py sting.py styles.py pool.py trim.py credits.py musicpage.py presets.py wizard.py pack.schema.json /app/
# The design system's one copy for the plug-ins (DASH-866), from _shared/: docker build --build-context shared=_shared tv-station
COPY --from=shared ds-tokens.css ds-components.css /app/
>>>>>>> origin/main
COPY --from=studio /out/studio.js /out/studio.css /app/studio-dist/
COPY recipes /app/recipes/
COPY atkinson-hyperlegible-next.woff2 LICENSE-OFL.txt /app/
# The Python modules the app imports, compiled once here: the container's file system is read only, so otherwise
# every start compiles them again (measured 16 November 2026 on the other plug-ins: start 0.71 to 0.15 processor seconds).
RUN python3 -c "import modulefinder, py_compile, sys; f = modulefinder.ModuleFinder(path=['/app'] + sys.path); [f.run_script(p) for p in sys.argv[1:]]; [py_compile.compile(m.__file__, doraise=True) for m in f.modules.values() if (m.__file__ or '').endswith('.py')]" /app/app.py
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8080
CMD ["python3", "/app/app.py"]
