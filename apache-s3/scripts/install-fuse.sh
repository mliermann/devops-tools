#!/bin/bash
echo "Installing fuse..."
git clone https://github.com/libfuse/libfuse.git
#tar xzf fuse-3.8.0.tar.gz
cd libfuse
mkdir build
cd build
echo "Starting at" `date`
meson ..
ninja -v

echo "Completed at" `date`
export PKG_CONFIG_PATH=/usr/local/lib/pkgconfig
ldconfig
