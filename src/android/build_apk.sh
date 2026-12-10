#!/bin/bash
set -e
BT=/tmp/sdk_bt/android-14
JAR=/tmp/sdk_plat/android-34/android.jar
P=/tmp/apkbuild
cd "$P"

# 1) 网页
cp /workspace/地豆条游戏屋.html assets/index.html
echo "index.html  $(stat -c%s assets/index.html) bytes"

# 2) 资源
rm -rf gen classes dexout compiled.zip
"$BT/aapt2" compile --dir res -o compiled.zip
"$BT/aapt2" link -o app-unsigned.apk -I "$JAR" \
  --manifest AndroidManifest.xml -R compiled.zip --java gen --auto-add-overlay

# 3) 代码
mkdir -p classes dexout
find src gen -name '*.java' > /tmp/srclist.txt
javac -source 8 -target 8 -bootclasspath "$JAR" -d classes @/tmp/srclist.txt
find classes -name '*.class' > /tmp/classlist.txt
"$BT/d8" --min-api 21 --output dexout $(cat /tmp/classlist.txt | tr '\n' ' ')

# 4) 合包：dex + assets
cp app-unsigned.apk app-dex.apk
cd dexout && zip -q ../app-dex.apk classes.dex && cd ..
zip -q app-dex.apk assets/index.html

# 5) 对齐 + 签名
"$BT/zipalign" -f 4 app-dex.apk app-aligned.apk
OUT="/tmp/apkbuild/游戏屋_v2.5.apk"
"$BT/apksigner" sign --ks dido-arcade.keystore --ks-pass pass:dido2026 \
  --key-pass pass:dido2026 --ks-key-alias dido --v1-signing-enabled true \
  --v2-signing-enabled true --v3-signing-enabled true \
  --out "$OUT" app-aligned.apk
"$BT/apksigner" verify --print-certs "$OUT" | head -5
echo "OK $OUT  $(stat -c%s "$OUT") bytes"
