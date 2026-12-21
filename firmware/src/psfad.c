#include "psfad.h"
#include "uECC.h"
#include <string.h>
static void p32(uint8_t *p, uint32_t v) { p[0]=v>>24; p[1]=v>>16; p[2]=v>>8; p[3]=v; }
static uint32_t g32(const uint8_t *p) { return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3]; }

/* ---- Noise symmetric state (revision 34, section 5.2) ---- */
static void mixhash(noise_sym *s, const uint8_t *d, size_t n) { sha256_ctx c; sha256_init(&c); sha256_update(&c, s->h, 32); sha256_update(&c, d, n); sha256_final(&c, s->h); }
static void hkdf2(uint8_t a[32], uint8_t b[32], const uint8_t ck[32], const uint8_t *ikm, size_t n) {
    uint8_t t[32]; hmac_ctx c; static const uint8_t two = 2;
    hmac_sha256(t, ck, 32, ikm, n); hkdf_expand1(a, t, "", 0);
    hmac_init(&c, t, 32); sha256_update(&c.i, a, 32); sha256_update(&c.i, &two, 1); hmac_final(&c, b); wipe(t, 32); wipe(&c, sizeof c); }
static void mixkey(noise_sym *s, uint8_t dh[32]) { uint8_t a[32]; hkdf2(a, s->k, s->ck, dh, 32); memcpy(s->ck, a, 32); wipe(a, 32); wipe(dh, 32); s->n = 0; }
static void nonce(uint8_t iv[12], uint32_t n) { memset(iv, 0, 12); p32(iv + 8, n); }
static void enc_hash(noise_sym *s, const uint8_t *pt, size_t n, uint8_t *ct) {
    gcm_ctx g; uint8_t iv[12]; gcm_init(&g, s->k); nonce(iv, s->n++); gcm_seal(&g, iv, s->h, 32, pt, n, ct); mixhash(s, ct, n + 16); wipe(&g, sizeof g); }
static int dec_hash(noise_sym *s, const uint8_t *ct, size_t n, uint8_t *pt) {
    gcm_ctx g; uint8_t iv[12]; gcm_init(&g, s->k); nonce(iv, s->n++); int ok = gcm_open(&g, iv, s->h, 32, ct, n, pt);
    if (ok) mixhash(s, ct, n + 16); wipe(&g, sizeof g); return ok; }
static int dh(uint8_t out[32], const uint8_t k[32], const uint8_t u[32]) {
    uint8_t r[32]; platform_random(r, 32); x25519(out, k, u, r); uint32_t z = 0; for (int i = 0; i < 32; i++) z |= out[i]; return z != 0; }

int ps_finish_enrol(fe_record *r, const uint8_t root[32]) {
    uint8_t sk[32], b[32]; hkdf_expand1(sk, root, "x25519", 6); platform_random(b, 32); x25519_base(r->pk, sk, b); wipe(sk, 32); return PS_OK; }

int ps_boot(device *d, const fe_record *r, const uint8_t *sram, size_t n, uint32_t counter, const uint8_t *pks, const uint8_t *pkv) {
    return ps_boot_ex(d, r, sram, n, counter, pks, pkv, 0, 0, 0, 0, 0); }
int ps_boot_ex(device *d, const fe_record *r, const uint8_t *sram, size_t n, uint32_t counter, const uint8_t *pks, const uint8_t *pkv,
               size_t region, const uint8_t *sin, uint8_t *sout, int rotate, fe_record *nrec) {
    uint8_t root[32], m[FE_BLOCKS*FE_MSG]; platform_random(m, sizeof m);
    memset(d, 0, sizeof *d);
    int ok = fe_reproduce_w(r, root, sram, n, m, d->w);
    hkdf_expand1(d->sk, root, "x25519", 6); wipe(m, sizeof m);
    d->pk_server = pks; d->pk_vendor = pkv; d->counter = counter;
    if (!ok) { wipe(root, 32); ps_end(d); return PS_PUF; }
    if (sin && sout && !fe_accumulate(root, sram, region, sin, sout)) { wipe(root, 32); ps_end(d); return PS_STATE; }
    if (rotate && sout && nrec) {                                       /* re-enrol from the accumulated evidence */
        uint8_t seed[FE_BLOCKS*FE_MSG], nroot[32], sk2[32], bl[32]; platform_random(seed, sizeof seed);
        if (!fe_enroll_state(nrec, nroot, r->id, root, region, sout, sout, seed)) { wipe(root, 32); ps_end(d); return PS_STATE; }
        hkdf_expand1(sk2, nroot, "x25519", 6); platform_random(bl, 32); x25519_base(nrec->pk, sk2, bl);
        memcpy(d->newpk, nrec->pk, 32); d->rotate = 1; wipe(sk2, 32); wipe(nroot, 32); wipe(seed, sizeof seed);
    }
    wipe(root, 32); return PS_OK;
}
int ps_m1(device *d, const fe_record *r, uint8_t out[M1_LEN]) {
    static const char name[32] = "Noise_KK_25519_AESGCM_SHA256";
    uint8_t t[32], pro[26]; noise_sym *s = &d->ss;
    memcpy(s->h, name, 32); memcpy(s->ck, name, 32);
    memcpy(pro, "PUF-SFAD/2", 10); memcpy(pro + 10, r->id, 16); mixhash(s, pro, 26);
    mixhash(s, r->pk, 32); mixhash(s, d->pk_server, 32);
    platform_random(d->e, 32); platform_random(t, 32);
    memcpy(out, r->id, 16); x25519_base(out + 16, d->e, t); mixhash(s, out + 16, 32);
    if (!dh(t, d->e, d->pk_server)) return PS_AUTH; mixkey(s, t);     /* es */
    if (!dh(t, d->sk, d->pk_server)) return PS_AUTH; mixkey(s, t);    /* ss */
    uint8_t pt[8] = {0}; p32(pt, d->counter); for (int i = 0; i < FE_BLOCKS && i < 4; i++) pt[4 + i] = d->w[i];  /* telemetry */
    enc_hash(s, pt, 8, out + 48); return PS_OK;
}
int ps_vendor_verify(const manifest *m, const uint8_t sig[64], const uint8_t pk[64]) {
    uint8_t h[32]; sha256(h, m, sizeof *m); return uECC_verify(pk, h, 32, sig, uECC_secp256r1()); }
int ps_m2(device *d, const uint8_t in[M2_LEN]) {
    uint8_t t[32], pt[M2_PT]; noise_sym *s = &d->ss;
    mixhash(s, in, 32);
    if (!dh(t, d->e, in)) return PS_AUTH; mixkey(s, t);               /* ee */
    if (!dh(t, d->sk, in)) return PS_AUTH; mixkey(s, t);              /* se */
    wipe(d->e, 32); wipe(d->sk, 32);
    if (!dec_hash(s, in + 32, M2_PT, pt)) { ps_end(d); return PS_AUTH; }
    memcpy(&d->m, pt, sizeof d->m); memcpy(d->kfw, pt + sizeof d->m + 64, 32); wipe(pt + sizeof d->m + 64, 32);
    if (memcmp(d->m.magic, "PSFM", 4) || g32(d->m.chunk) != CHUNK || !ps_vendor_verify(&d->m, pt + sizeof d->m, d->pk_vendor)) { ps_end(d); return PS_SIG; }
    if (g32(d->m.version) <= d->counter) { ps_end(d); return PS_ROLLBACK; }
    uint8_t k2[32]; hkdf2(d->k_i2r, k2, s->ck, (const uint8_t *)"", 0); wipe(k2, 32); wipe(s, sizeof *s);
    return PS_OK;
}
void ps_chunk_key(gcm_ctx *g, const uint8_t kfw[32], uint32_t idx) {
    uint8_t info[8], k[32]; memcpy(info, "chnk", 4); p32(info + 4, idx); hkdf_expand1(k, kfw, info, 8); gcm_init(g, k); wipe(k, 32); }
int ps_image(device *d, const uint8_t *ct, uint8_t *pt) {
    uint32_t left = g32(d->m.size), i = 0; sha256_ctx c; uint8_t h[32], iv[12] = {0}; gcm_ctx g;
    sha256_init(&c);
    while (left) { uint32_t n = left < CHUNK ? left : CHUNK;
        ps_chunk_key(&g, d->kfw, i++);
        if (!gcm_open(&g, iv, (const uint8_t *)&d->m, sizeof d->m, ct, n, pt)) { wipe(&g, sizeof g); return PS_IMAGE; }
        sha256_update(&c, pt, n); ct += n + 16; pt += n; left -= n; }
    wipe(&g, sizeof g); sha256_final(&c, h);
    if (!ct_eq(h, d->m.hash, 32)) return PS_IMAGE;
    d->counter = g32(d->m.version); return PS_OK;
}
void ps_m3(device *d, uint8_t out[M3_LEN]) {
    gcm_ctx g; uint8_t iv[12], pt[40] = {0}; p32(pt, d->counter); pt[6] = d->rotate; pt[7] = 1; nonce(iv, 0);
    if (d->rotate) memcpy(pt + 8, d->newpk, 32);                       /* authenticated key rotation */
    gcm_init(&g, d->k_i2r); gcm_seal(&g, iv, 0, 0, pt, 40, out); wipe(&g, sizeof g); }
void ps_end(device *d) { wipe(d, sizeof *d); }
