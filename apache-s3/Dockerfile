FROM ubuntu:bionic
MAINTAINER eterna2 <eterna2@hotmail.com>

RUN apt-get update && apt-get install -y \
  automake \
  autotools-dev \
  g++ \
  git \
  libcurl4-gnutls-dev \
  libssl-dev \
  libxml2-dev \
  make \
  pkg-config \
  supervisor \ 
  apache2 \
  wget \
  meson \
  ninja-build \
  udev \
  fuse \
  libudev-dev \
  kmod \
  libfuse2 \
  libfuse-dev

WORKDIR /home/

ENV APACHE_WEBROOT /home/shared/s3/

COPY scripts/install.sh /tmp/install.sh
COPY scripts/install-fuse.sh /tmp/install-fuse.sh
RUN chmod +x /tmp/install*
RUN . /tmp/install-fuse.sh
# RUN modprobe fuse

WORKDIR /home/
#RUN . /tmp/install.sh
# adding install steps for S3FS-Fuse right here
RUN git clone https://github.com/s3fs-fuse/s3fs-fuse.git
RUN export PKG_CONFIG_PATH=/usr/local/lib/pkgconfig
WORKDIR s3fs-fuse
RUN ./autogen.sh
RUN ./configure --prefix=/usr --with-openssl
RUN make
RUN make install

COPY config/fuse.conf /etc/fuse.conf
COPY config/supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY config/apache2.conf /etc/apache2/apache2.conf
COPY config/apache-default.conf /etc/apache2/sites-available/000-default.conf

RUN mkdir /scripts
COPY scripts/runS3fs.sh /scripts/runS3fs.sh
COPY scripts/startup.sh /scripts/startup.sh
RUN chmod +x /scripts/*
COPY ENVVARS /etc/s3env

CMD ["/scripts/startup.sh"]
