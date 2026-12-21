#!/usr/bin/env bash
# Cross-build the benchmark image for each core at -O2, plus a size report at -Os.
set -euo pipefail
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; CC="$T/arm/bin/arm-none-eabi-gcc"; cd "$(dirname "$0")"
B="$T/build"; mkdir -p "$B"
U="-DuECC_SUPPORTS_secp160r1=0 -DuECC_SUPPORTS_secp192r1=0 -DuECC_SUPPORTS_secp224r1=0 -DuECC_SUPPORTS_secp256k1=0"
one() { # name cpu opt extra-sources...
  local n=$1 cpu=$2 opt=$3; shift 3
  "$CC" -mcpu=$cpu -mthumb $opt -g0 -ffunction-sections -fdata-sections -fomit-frame-pointer -Wall -Isrc -Ithird_party $U ${D:-} \
    --specs=nano.specs --specs=nosys.specs -nostartfiles -Wl,--gc-sections -T bench/link.ld -o "$B/$n.elf" \
    bench/startup.c bench/bench.c src/*.c third_party/uECC.c "$@" 2> "$B/$n.log" || { grep -m5 error "$B/$n.log"; exit 1; }
  "$T/arm/bin/arm-none-eabi-objcopy" -O binary "$B/$n.elf" "$B/$n.bin"; }
A=third_party/x25519-cortex-m4-gcc.s; F="-DX25519_UECC -DuECC_SUPPORTS_x25519=1 -DuECC_CONSTANT_TIME=1"
# <core>: assembly-backed X25519;  <core>p: portable C, blinded ladder;  <core>s: assembly-backed, -Os
D="$F" one m0 cortex-m0plus -O2 & D="$F" one m3 cortex-m3 -O2 & D="-DX25519_M4ASM" one m4 cortex-m4 -O2 $A &
one m0p cortex-m0plus -O2 & one m3p cortex-m3 -O2 & D="-DASM_X25519" one m4p cortex-m4 -O2 $A &
D="$F" one m0s cortex-m0plus -Os & D="$F" one m3s cortex-m3 -Os & D="-DX25519_M4ASM" one m4s cortex-m4 -Os $A & wait
"$T/arm/bin/arm-none-eabi-size" "$B"/m?.elf "$B"/m?[ps].elf
