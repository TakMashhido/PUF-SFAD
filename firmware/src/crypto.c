#include "crypto.h"
#include <string.h>

int ct_eq(const void *a, const void *b, size_t n) {
    const uint8_t *x = a, *y = b; uint32_t d = 0;
    while (n--) d |= *x++ ^ *y++;
    return (int)(1 & ((d - 1) >> 8));
}
void wipe(void *p, size_t n) { volatile uint8_t *v = p; while (n--) *v++ = 0; }

/* ---------------------------------------------------------------- SHA-256 */
static const uint32_t K[64] = {
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define ROR(x,n) (((x)>>(n))|((x)<<(32-(n))))
static uint32_t be32(const uint8_t *p) { return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3]; }
static void pbe32(uint8_t *p, uint32_t v) { p[0]=v>>24; p[1]=v>>16; p[2]=v>>8; p[3]=v; }
static void sha_block(uint32_t s[8], const uint8_t *p) {
    uint32_t w[16], a=s[0],b=s[1],c=s[2],d=s[3],e=s[4],f=s[5],g=s[6],h=s[7];
    for (int i = 0; i < 64; i++) {
        uint32_t x;
        if (i < 16) x = w[i] = be32(p + 4*i);
        else { uint32_t y=w[(i+1)&15], z=w[(i+14)&15];
               x = w[i&15] += (ROR(y,7)^ROR(y,18)^(y>>3)) + w[(i+9)&15] + (ROR(z,17)^ROR(z,19)^(z>>10)); }
        uint32_t t1 = h + (ROR(e,6)^ROR(e,11)^ROR(e,25)) + (g^(e&(f^g))) + K[i] + x;
        uint32_t t2 = (ROR(a,2)^ROR(a,13)^ROR(a,22)) + ((a&b)|(c&(a|b)));
        h=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
    }
    s[0]+=a;s[1]+=b;s[2]+=c;s[3]+=d;s[4]+=e;s[5]+=f;s[6]+=g;s[7]+=h;
}
void sha256_init(sha256_ctx *c) {
    static const uint32_t iv[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    memcpy(c->h, iv, 32); c->len = 0; c->n = 0;
}
void sha256_update(sha256_ctx *c, const void *d, size_t n) {
    const uint8_t *p = d; c->len += n;
    while (n) {
        if (c->n == 0 && n >= 64) { sha_block(c->h, p); p += 64; n -= 64; continue; }
        size_t m = 64 - c->n; if (m > n) m = n;
        memcpy(c->buf + c->n, p, m); c->n += m; p += m; n -= m;
        if (c->n == 64) { sha_block(c->h, c->buf); c->n = 0; }
    }
}
void sha256_final(sha256_ctx *c, uint8_t out[32]) {
    uint64_t bits = c->len * 8; uint32_t n = c->n;
    c->buf[n++] = 0x80;
    if (n > 56) { memset(c->buf + n, 0, 64 - n); sha_block(c->h, c->buf); n = 0; }
    memset(c->buf + n, 0, 56 - n); pbe32(c->buf + 56, bits >> 32); pbe32(c->buf + 60, (uint32_t)bits);
    sha_block(c->h, c->buf);
    for (int i = 0; i < 8; i++) pbe32(out + 4*i, c->h[i]);
}
void sha256(uint8_t out[32], const void *d, size_t n) { sha256_ctx c; sha256_init(&c); sha256_update(&c, d, n); sha256_final(&c, out); }
void hmac_init(hmac_ctx *c, const uint8_t *k, size_t kn) {
    uint8_t b[64] = {0};
    if (kn > 64) sha256(b, k, kn); else if (kn) memcpy(b, k, kn);
    for (int i = 0; i < 64; i++) b[i] ^= 0x36;
    sha256_init(&c->i); sha256_update(&c->i, b, 64);
    for (int i = 0; i < 64; i++) b[i] ^= 0x36 ^ 0x5c;
    sha256_init(&c->o); sha256_update(&c->o, b, 64); wipe(b, 64);
}
void hmac_final(hmac_ctx *c, uint8_t out[32]) { uint8_t t[32]; sha256_final(&c->i, t); sha256_update(&c->o, t, 32); sha256_final(&c->o, out); wipe(t, 32); }
void hmac_sha256(uint8_t out[32], const uint8_t *k, size_t kn, const void *d, size_t n) {
    hmac_ctx c; hmac_init(&c, k, kn); sha256_update(&c.i, d, n); hmac_final(&c, out); wipe(&c, sizeof c); }
void hkdf_extract(uint8_t prk[32], const uint8_t *salt, size_t sn, const uint8_t *ikm, size_t in) { hmac_sha256(prk, salt, sn, ikm, in); }
void hkdf_expand1(uint8_t out[32], const uint8_t prk[32], const void *info, size_t n) {
    static const uint8_t one = 1; hmac_ctx c; hmac_init(&c, prk, 32);
    sha256_update(&c.i, info, n); sha256_update(&c.i, &one, 1); hmac_final(&c, out); wipe(&c, sizeof c); }

/* ------------------------------------------------- AES-256-GCM (table lookups in
 * tightly coupled SRAM/flash without data cache: time does not depend on the index) */
static const uint8_t S[256] = {
#include "aes_sbox.inc"
};
static uint32_t subw(uint32_t w) { return (uint32_t)S[w>>24]<<24|(uint32_t)S[w>>16&255]<<16|(uint32_t)S[w>>8&255]<<8|S[w&255]; }
void aes256_init(uint32_t rk[60], const uint8_t key[32]) {
    uint32_t rc = 1;
    for (int i = 0; i < 8; i++) rk[i] = be32(key + 4*i);
    for (int i = 8; i < 60; i++) {
        uint32_t t = rk[i-1];
        if (i % 8 == 0) { t = subw(t<<8|t>>24) ^ rc<<24; rc <<= 1; } else if (i % 8 == 4) t = subw(t);
        rk[i] = rk[i-8] ^ t;
    }
}
static uint32_t mixcol(uint32_t x) {
    uint32_t y = ((x & 0x7f7f7f7f) << 1) ^ (((x >> 7) & 0x01010101) * 0x1b), z = x ^ y;
    return y ^ ROR(z, 24) ^ ROR(x, 16) ^ ROR(x, 8);
}
void aes256_enc(const uint32_t rk[60], const uint8_t in[16], uint8_t out[16]) {
    uint32_t a=be32(in)^rk[0], b=be32(in+4)^rk[1], c=be32(in+8)^rk[2], d=be32(in+12)^rk[3];
    for (int r = 1; ; r++) {
        rk += 4;
#define R(p,q,s,t) ((uint32_t)S[p>>24]<<24|(uint32_t)S[q>>16&255]<<16|(uint32_t)S[s>>8&255]<<8|S[t&255])
        uint32_t e=R(a,b,c,d), f=R(b,c,d,a), g=R(c,d,a,b), h=R(d,a,b,c);
        if (r == 14) { pbe32(out,e^rk[0]); pbe32(out+4,f^rk[1]); pbe32(out+8,g^rk[2]); pbe32(out+12,h^rk[3]); return; }
        a=mixcol(e)^rk[0]; b=mixcol(f)^rk[1]; c=mixcol(g)^rk[2]; d=mixcol(h)^rk[3];
    }
}
void gcm_init(gcm_ctx *c, const uint8_t key[32]) {
    uint8_t h[16] = {0}; uint32_t v[4];
    aes256_init(c->rk, key); aes256_enc(c->rk, h, h);
    for (int i = 0; i < 4; i++) { v[i] = be32(h + 4*i); c->H[0][i] = 0; }
    for (int i = 8; i; i >>= 1) {
        memcpy(c->H[i], v, 16);
        uint32_t m = -(v[3] & 1);
        v[3]=v[3]>>1|v[2]<<31; v[2]=v[2]>>1|v[1]<<31; v[1]=v[1]>>1|v[0]<<31; v[0]=v[0]>>1^(m&0xe1000000);
    }
    for (int i = 2; i < 16; i <<= 1) for (int j = 1; j < i; j++) for (int k = 0; k < 4; k++) c->H[i+j][k] = c->H[i][k]^c->H[j][k];
}
static const uint16_t red4[16]={0x0000,0x1c20,0x3840,0x2460,0x7080,0x6ca0,0x48c0,0x54e0,0xe100,0xfd20,0xd940,0xc560,0x9180,0x8da0,0xa9c0,0xb5e0};
static void ghash_mul(const gcm_ctx *c, uint32_t y[4]) {
    uint32_t a=0,b=0,d=0,e=0;
    for (int w = 3; w >= 0; w--) { uint32_t x = y[w];
        for (int i = 0; i < 8; i++, x >>= 4) {
            uint32_t r = red4[e & 15]; e=e>>4|d<<28; d=d>>4|b<<28; b=b>>4|a<<28; a=a>>4^r<<16;
            const uint32_t *h = c->H[x & 15]; a^=h[0]; b^=h[1]; d^=h[2]; e^=h[3];
        } }
    y[0]=a;y[1]=b;y[2]=d;y[3]=e;
}
static void ghash(const gcm_ctx *c, uint32_t y[4], const uint8_t *p, size_t n) {
    while (n) { uint8_t t[16]; const uint8_t *q = p; size_t m = 16;
        if (n < 16) { memset(t, 0, 16); memcpy(t, p, n); q = t; m = n; }
        for (int i = 0; i < 4; i++) y[i] ^= be32(q + 4*i);
        ghash_mul(c, y); p += m; n -= m; }
}
void gcm_ctr(const gcm_ctx *c, const uint8_t iv[12], uint32_t blk, const uint8_t *in, uint8_t *out, size_t n) {
    uint8_t cb[16], ks[16]; memcpy(cb, iv, 12);
    while (n) { size_t m = n < 16 ? n : 16; pbe32(cb + 12, blk++); aes256_enc(c->rk, cb, ks);
        for (size_t i = 0; i < m; i++) out[i] = in[i] ^ ks[i];
        in += m; out += m; n -= m; }
    wipe(ks, 16);
}
void gcm_tag(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an, const uint8_t *ct, size_t n, uint8_t tag[16]) {
    uint32_t y[4] = {0}; uint8_t t[16];
    ghash(c, y, ad, an); ghash(c, y, ct, n);
    y[0] ^= (uint32_t)((uint64_t)an >> 29); y[1] ^= (uint32_t)(an << 3); y[2] ^= (uint32_t)((uint64_t)n >> 29); y[3] ^= (uint32_t)(n << 3);
    ghash_mul(c, y);
    for (int i = 0; i < 4; i++) pbe32(t + 4*i, y[i]);
    gcm_ctr(c, iv, 1, t, tag, 16);
}
void gcm_seal(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an, const uint8_t *pt, size_t n, uint8_t *ct) {
    gcm_ctr(c, iv, 2, pt, ct, n); gcm_tag(c, iv, ad, an, ct, n, ct + n); }
int gcm_open(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an, const uint8_t *ct, size_t n, uint8_t *pt) {
    uint8_t t[16]; gcm_tag(c, iv, ad, an, ct, n, t);
    if (!ct_eq(t, ct + n, 16)) return 0;
    gcm_ctr(c, iv, 2, ct, pt, n); return 1;
}

/* ------------------------------------------------- X25519, 20 limbs of 13 bits */
#if !defined(X25519_M4ASM) && !defined(X25519_UECC)
typedef uint32_t fe[20];
#define M13 8191u
static void carry(fe r) {                 /* value < 2^273 -> limbs <= 8192 */
    uint32_t c = 0;
    for (int k = 0; k < 2; k++) {
        for (int i = 0; i < 20; i++) { c += r[i]; r[i] = c & M13; c >>= 13; }
        c *= 608;                          /* 2^260 = 19 * 2^5 */
    }
    r[0] += c; c = r[0] >> 13; r[0] &= M13; r[1] += c;
}
static void fadd(fe r, const fe a, const fe b) { for (int i = 0; i < 20; i++) r[i] = a[i] + b[i]; carry(r); }
static void fsub(fe r, const fe a, const fe b) {
    r[0] = a[0] + 2*(8192-608) - b[0]; for (int i = 1; i < 20; i++) r[i] = a[i] + 2*8191 - b[i]; carry(r); }
static void fred(fe r, uint32_t t[40]) {
    uint32_t c = 0;
    for (int i = 0; i < 39; i++) { c += t[i]; t[i] = c & M13; c >>= 13; }
    t[39] = c;
    for (int i = 0; i < 20; i++) r[i] = t[i] + 608 * t[i + 20];
    carry(r);
}
static void fmul(fe r, const fe a, const fe b) {
    uint32_t t[40];
    for (int k = 0; k < 39; k++) {
        uint32_t s = 0; int lo = k < 20 ? 0 : k - 19, hi = k < 20 ? k : 19;
        const uint32_t *p = a + lo, *q = b + (k - lo);
        for (int n = hi - lo + 1; n; n--) s += *p++ * *q--;
        t[k] = s;
    }
    fred(r, t);
}
static void fsq(fe r, const fe a) {
    uint32_t t[40];
    for (int k = 0; k < 39; k++) {
        uint32_t s = 0; int lo = k < 20 ? 0 : k - 19;
        const uint32_t *p = a + lo, *q = a + (k - lo);
        while (p < q) s += *p++ * *q--;
        s <<= 1; if (p == q) s += *p * *p;
        t[k] = s;
    }
    fred(r, t);
}
static void fsmall(fe r, const fe a, uint32_t m) {
    uint32_t c = 0;
    for (int i = 0; i < 20; i++) { uint32_t v = a[i] * m + c; r[i] = v & M13; c = v >> 13; }
    r[0] += (c & M13) * 608; r[1] += (c >> 13) * 608; carry(r);
}
static void cswap(fe a, fe b, uint32_t s) { s = -s; for (int i = 0; i < 20; i++) { uint32_t x = s & (a[i]^b[i]); a[i]^=x; b[i]^=x; } }
static void frombytes(fe r, const uint8_t *s) {
    uint32_t acc = 0; int n = 0, j = 0;
    for (int i = 0; i < 32; i++) { acc |= (uint32_t)(i == 31 ? s[i] & 127 : s[i]) << n; n += 8; if (n >= 13) { r[j++] = acc & M13; acc >>= 13; n -= 13; } }
    r[j++] = acc; while (j < 20) r[j++] = 0;
}
static void tobytes(uint8_t *s, fe a) {
    fe t; memcpy(t, a, sizeof t); carry(t);
    for (int k = 0; k < 2; k++) {         /* fold bits >= 255 (limb 19 holds bits 247..259) */
        uint32_t c = (t[19] >> 8) * 19; t[19] &= 255;
        for (int i = 0; i < 20; i++) { c += t[i]; t[i] = c & M13; c >>= 13; if (i == 19) t[19] |= c << 13; }
    }
    uint32_t c = 19; fe u;                /* conditional subtract p */
    for (int i = 0; i < 20; i++) { c += t[i]; u[i] = c & M13; c >>= 13; }
    uint32_t m = -((u[19] >> 8) & 1); u[19] &= 255;
    for (int i = 0; i < 20; i++) t[i] = (t[i] & ~m) | (u[i] & m);
    uint32_t acc = 0; int n = 0, j = 0;
    for (int i = 0; i < 20; i++) { acc |= t[i] << n; n += 13; while (n >= 8 && j < 32) { s[j++] = acc; acc >>= 8; n -= 8; } }
    if (j < 32) s[j] = acc;
}
#endif
#if defined(X25519_M4ASM)                  /* third_party/x25519-cortex-m4-gcc.s */
void curve25519_scalarmult(uint8_t *, const uint8_t *, const uint8_t *);
void x25519(uint8_t out[32], const uint8_t k[32], const uint8_t u[32], const uint8_t *blind) { (void)blind; curve25519_scalarmult(out, k, u); }
#elif defined(X25519_UECC)                 /* micro-ecc Thumb assembly, blinded and constant time */
#include "uECC.h"
static int urng(uint8_t *d, unsigned n) { extern void platform_random(uint8_t *, size_t); platform_random(d, n); return 1; }
void x25519(uint8_t out[32], const uint8_t k[32], const uint8_t u[32], const uint8_t *blind) {
    (void)blind; uECC_set_rng(urng); uint8_t p[32]; memcpy(p, u, 32); if (!uECC_x25519_shared_secret(p, k, out)) memset(out, 0, 32); }
#else
void x25519(uint8_t out[32], const uint8_t k[32], const uint8_t u[32], const uint8_t *blind) {
    fe x1, x2 = {1}, z2 = {0}, x3, z3 = {1}, a, b, c, d; uint32_t sw = 0;
    frombytes(x1, u); memcpy(x3, x1, sizeof x1);
    if (blind) { frombytes(z3, blind); z3[0] |= 1; memcpy(x2, z3, sizeof z3); fmul(x3, x1, z3); }
    for (int i = 254; i >= 0; i--) {
        uint32_t e = k[i>>3]; if (i>>3 == 0) e &= 248; if (i>>3 == 31) e = (e & 127) | 64;
        e = (e >> (i & 7)) & 1; sw ^= e; cswap(x2, x3, sw); cswap(z2, z3, sw); sw = e;
        fadd(a, x2, z2); fsub(b, x2, z2); fadd(c, x3, z3); fsub(d, x3, z3);
        fmul(d, d, a); fmul(c, c, b); fsq(a, a); fsq(b, b);
        fadd(x3, d, c); fsq(x3, x3); fsub(z3, d, c); fsq(z3, z3); fmul(z3, z3, x1);
        fmul(x2, a, b); fsub(b, a, b); fsmall(c, b, 121665); fadd(c, c, a); fmul(z2, b, c);
    }
    cswap(x2, x3, sw); cswap(z2, z3, sw);
    /* z^(p-2) */
    fe z, t0, t1; memcpy(z, z2, sizeof z);
    fsq(t0, z); fsq(t1, t0); fsq(t1, t1); fmul(t1, t1, z); fmul(t0, t0, t1);           /* 11 */
    fsq(a, t0); fmul(a, a, t1);                                                       /* 2^5-1 */
    fsq(b, a); for (int i = 1; i < 5; i++) fsq(b, b); fmul(b, b, a);                   /* 2^10-1 */
    fsq(c, b); for (int i = 1; i < 10; i++) fsq(c, c); fmul(c, c, b);                  /* 2^20-1 */
    fsq(d, c); for (int i = 1; i < 20; i++) fsq(d, d); fmul(d, d, c);                  /* 2^40-1 */
    fsq(d, d); for (int i = 1; i < 10; i++) fsq(d, d); fmul(b, d, b);                  /* 2^50-1 */
    fsq(c, b); for (int i = 1; i < 50; i++) fsq(c, c); fmul(c, c, b);                  /* 2^100-1 */
    fsq(d, c); for (int i = 1; i < 100; i++) fsq(d, d); fmul(d, d, c);                 /* 2^200-1 */
    fsq(d, d); for (int i = 1; i < 50; i++) fsq(d, d); fmul(d, d, b);                  /* 2^250-1 */
    for (int i = 0; i < 5; i++) fsq(d, d); fmul(d, d, t0);
    fmul(x2, x2, d); tobytes(out, x2);
    wipe(x2, sizeof x2); wipe(z2, sizeof z2); wipe(x3, sizeof x3); wipe(z3, sizeof z3); wipe(d, sizeof d);
}
#endif
void x25519_base(uint8_t out[32], const uint8_t k[32], const uint8_t *blind) { static const uint8_t nine[32] = {9}; x25519(out, k, nine, blind); }
