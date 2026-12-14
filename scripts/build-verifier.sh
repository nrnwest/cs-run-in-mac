#!/bin/sh
set -eu
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
cd "${1:?Вкажіть окремий каталог збірки}"
fetch_verified() {
    if [ ! -e "$1" ]; then
        curl -q -fsSL --proto '=https' --proto-redir '=https' -o "$1" "$2"
    fi
    printf '%s  %s\n' "$3" "$1" | shasum -a 256 -c -
}
fetch_verified openssl-4.1.0.tar.gz https://github.com/openssl/openssl/releases/download/openssl-4.1.0/openssl-4.1.0.tar.gz 50c17baf54cb008f6ce42d50deb4b28050a1aad711636cabd4b241c7e90cc2fd
fetch_verified osslsigncode-2.16.tar.gz https://github.com/mtrojnar/osslsigncode/archive/refs/tags/2.16.tar.gz c8fce7cdb0f1643d98a6689cb3106fda8265f17014fd7912856c9473f9b141a7
mkdir verifier
cd verifier
tar xf ../openssl-4.1.0.tar.gz
tar xf ../osslsigncode-2.16.tar.gz
root=$PWD
(
    cd openssl-4.1.0
    ./Configure darwin64-arm64-cc no-shared no-tests no-module no-autoload-config no-dso --prefix=/usr/local --openssldir=/etc/ssl
    make -j5 build_libs
    make install_dev DESTDIR="$root/stage"
)
cmake -S osslsigncode-2.16 -B build -DCMAKE_BUILD_TYPE=Release "-DCMAKE_C_FLAGS=-ffile-prefix-map=$root=." \
    -DOPENSSL_ROOT_DIR="$root/stage/usr/local" -DOPENSSL_USE_STATIC_LIBS=TRUE \
    -DOPENSSL_INCLUDE_DIR="$root/stage/usr/local/include" -DOPENSSL_SSL_LIBRARY="$root/stage/usr/local/lib/libssl.a" \
    -DOPENSSL_CRYPTO_LIBRARY="$root/stage/usr/local/lib/libcrypto.a"
cmake --build build --parallel 4 --target osslsigncode
otool -L build/osslsigncode
