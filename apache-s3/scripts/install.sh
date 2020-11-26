#!/bin/bash
echo "Installing S3FS..."
git clone https://github.com/s3fs-fuse/s3fs-fuse.git
cd s3fs-fuse/ && ./autogen.sh && ./configure --prefix=/usr --with-openssl && make --trace && make -f Makefile -w -d --trace install
