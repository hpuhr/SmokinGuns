# Build environment for the portable engine: Debian 11 (glibc 2.31), so that the engine runs on
# Debian 11, Ubuntu 21.04, RHEL 9, Fedora 34 and everything newer.
FROM debian:bullseye
# Debian 11 has reached its end of life: its packages are on the archive server
RUN printf 'deb http://archive.debian.org/debian bullseye main\ndeb http://archive.debian.org/debian-security bullseye-security main\n' > /etc/apt/sources.list \
    && rm -f /etc/apt/sources.list.d/* \
    && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential cmake ninja-build python3 git ca-certificates pkg-config patchelf file \
        zlib1g-dev libgmp-dev nettle-dev libcurl4-openssl-dev libpng-dev libjpeg-dev libwebp-dev \
        libfreetype6-dev libglew-dev libopenal-dev libogg-dev libvorbis-dev libopus-dev \
        libopusfile-dev libncurses-dev libgl-dev libx11-dev \
    && rm -rf /var/lib/apt/lists/*
