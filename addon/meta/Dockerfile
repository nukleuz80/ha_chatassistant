ARG BUILD_FROM=matrixdotorg/synapse@sha256:b425a347880b59350e76cee66da0a0aa68476b564c356952a9597f2e3fc2cfcc
FROM ${BUILD_FROM}
USER root
RUN python -m pip install --no-cache-dir aiohttp==3.13.3
RUN set -eu; case "$(uname -m)" in \
    x86_64) arch=amd64; digest=4c198e63128d2695bcfd665943a314477fa4cd3914693944573986cb74f697b4 ;; \
    aarch64) arch=arm64; digest=6cb1958ba3e99953ae9ac9701a27779f73ed79e6099496d64d69ecd7fe21c89f ;; \
    *) exit 1 ;; esac; \
    curl -fsSL "https://github.com/mautrix/meta/releases/download/v0.2612.0/mautrix-meta-$arch" -o /usr/local/bin/mautrix-meta; \
    echo "$digest  /usr/local/bin/mautrix-meta" | sha256sum -c -; chmod 755 /usr/local/bin/mautrix-meta
COPY run.sh gateway.py NOTICE /
WORKDIR /data
ENTRYPOINT ["/bin/sh", "/run.sh"]
