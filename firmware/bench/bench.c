/* Benchmark image for cmsim. The first input byte selects the scenario. */
#include "psfad.h"
#include "uECC.h"
#include <string.h>
#define HC(n) __asm volatile("bkpt #" #n ::: "r0", "memory")
static void mark(uint32_t id) { register uint32_t r0 __asm("r0") = id; __asm volatile("bkpt #2" :: "r"(r0) : "memory"); }
static void srep(uint32_t id) { register uint32_t r0 __asm("r0") = id; __asm volatile("bkpt #6" :: "r"(r0) : "memory"); }
static uint32_t rd(void *p, uint32_t n) { register void *r0 __asm("r0") = p; register uint32_t r1 __asm("r1") = n; __asm volatile("bkpt #3" : "+r"(r0) : "r"(r1) : "memory"); return (uint32_t)r0; }
static void wr(const void *p, uint32_t n) { register const void *r0 __asm("r0") = p; register uint32_t r1 __asm("r1") = n; __asm volatile("bkpt #4" :: "r"(r0), "r"(r1) : "memory"); }
#define PAINT() HC(5)
static uint32_t rs[8]; static uint32_t rn;     /* deterministic generator, simulation only */
void platform_random(uint8_t *p, size_t n) { uint8_t b[32]; while (n) { rs[7] = rn++; sha256(b, rs, 32); size_t m = n < 32 ? n : 32; memcpy(p, b, m); p += m; n -= m; } }
static uint8_t sram[72192], unst[72192], ct[262144 + 64*16 + 16], pt[262144 + 4096], pks[32], pkv[64], sig[64], in[256], o[128], key[32], mask[FE_BLOCKS*FE_MSG];
static fe_record rec, nrec; static device d; static uint8_t sin_[FE_SEALED_LEN(24576)], sout_[FE_SEALED_LEN(24576)]; static uint32_t n, fwn; static gcm_ctx g;
#ifdef ASM_X25519
void curve25519_scalarmult(uint8_t *, const uint8_t *, const uint8_t *);
#endif
static void dec_image(void) { memcpy(d.kfw, key, 32); if (ps_image(&d, ct, pt)) HC(1); }
int main(void) {
    uint8_t mode, iv[12] = {0}; rd(&mode, 1); rd(rs, 28); rd(&n, 4); rd(&fwn, 4);
    if (mode == 'E') {                         /* enrolment, last step (reference + instability map in scratch flash) */
        uint8_t id[16], seed[FE_BLOCKS*FE_MSG], root[32]; rd(id, 16); rd(sram, n); rd(unst, n); platform_random(seed, sizeof seed);
        PAINT(); mark(0); uint32_t p = fe_enroll(&rec, root, id, sram, unst, n, seed); mark(1); ps_finish_enrol(&rec, root); mark(2); srep(1);
        wr(&p, 4); wr(&rec, sizeof rec); return 0; }
    if (mode == 'U') {                         /* complete update against a live server */
        rd(&rec, sizeof rec); rd(sram, n); rd(pks, 32); rd(pkv, 64);
        PAINT(); mark(0); int e = ps_boot(&d, &rec, sram, n, 0, pks, pkv); mark(1); srep(1); if (e) { wr(&e, 4); return 0; }
        PAINT(); mark(2); ps_m1(&d, &rec, o); mark(3); srep(2); wr(o, M1_LEN);
        rd(in, M2_LEN); PAINT(); mark(4); e = ps_m2(&d, in); mark(5); srep(3); if (e) { wr(&e, 4); return 0; }
        rd(ct, fwn + (fwn + CHUNK - 1) / CHUNK * 16); PAINT(); mark(6); e = ps_image(&d, ct, pt); mark(7); srep(4);
        PAINT(); mark(8); ps_m3(&d, o); mark(9); srep(5); wr(&e, 4); wr(o, M3_LEN); return 0; }
    if (mode == 'B') {                         /* baselines: same image, manifest and signature */
        rd(&rec, sizeof rec); rd(sram, n); rd(pkv, 64); rd(&d.m, sizeof d.m); rd(sig, 64); rd(key, 32); rd(ct, fwn + (fwn + CHUNK - 1) / CHUNK * 16);
        uint8_t h[32], root[32], a[32]; volatile int ok;
        PAINT(); mark(0); ok = ps_vendor_verify(&d.m, sig, pkv); mark(1); srep(1); if (!ok) return 0;     /* ECDSA */
        PAINT(); mark(2); sha256(h, ct, fwn); mark(3); srep(2);                                          /* plaintext hash */
        PAINT(); mark(4); dec_image(); mark(5); srep(3);                                                  /* chunked GCM + hash */
        PAINT(); mark(6); x25519(a, key, rs[0] ? (uint8_t *)pkv : 0, (uint8_t *)rs); mark(7); srep(4);    /* one X25519 */
        PAINT(); mark(8); aes256_init(g.rk, key); for (int i = 0; i < 6; i++) for (int j = 0; j < 4; j++) aes256_enc(g.rk, a, a); mark(9); srep(5); /* AES-KW of 32 bytes */
        PAINT(); mark(10); ok = fe_reproduce(&rec, root, sram, n, 0); mark(11); srep(6);                  /* FE without masking */
        platform_random(mask, sizeof mask);
        PAINT(); mark(12); ok = fe_reproduce(&rec, root, sram, n, mask); mark(13); srep(7);
        PAINT(); mark(14); hkdf_extract(a, iv, 12, root, 32); hkdf_expand1(a, a, "s", 1); mark(15); srep(8);
        uint8_t cw[32]; PAINT(); mark(16); for (int b = 0; b < FE_BLOCKS; b++) bch_encode(cw, mask + FE_MSG*b); mark(17); srep(9); /* reverse FE: encoder only */
        mark(18); gcm_init(&g, key); mark(19); gcm_ctr(&g, iv, 2, ct, pt, 4096); mark(20); gcm_tag(&g, iv, 0, 0, ct, 4096, h); mark(21);
        uint8_t m[FE_MSG]; mark(22); bch_decode(m, cw); mark(23); hmac_sha256(a, key, 32, pt, 64); mark(24);
#ifdef ASM_X25519
        mark(30); curve25519_scalarmult(a, key, pkv); mark(31);
#endif
        return 0; }
    if (mode == 'A') {                         /* in-field accumulation and re-enrolment */
        rd(&rec, sizeof rec); rd(sram, n); rd(pks, 32); rd(pkv, 64); rd(sin_, sizeof sin_);
        PAINT(); mark(0); int e = ps_boot_ex(&d, &rec, sram, n, 0, pks, pkv, 24576, sin_, sout_, 0, 0); mark(1); srep(1);
        PAINT(); mark(2); e |= ps_boot_ex(&d, &rec, sram, n, 0, pks, pkv, 24576, sin_, sout_, 1, &nrec); mark(3); srep(2);
        wr(&e, 4); return 0; }
    if (mode == 'T') {                         /* constant-time test: decoder cycles for supplied words */
        uint32_t cnt; rd(&cnt, 4); uint8_t cw[32], m[FE_MSG]; while (cnt--) { rd(cw, 32); mark(0); bch_decode(m, cw); mark(1); } return 0; }
    if (mode == 'X') {                         /* constant-time test: X25519 */
        uint32_t cnt; rd(&cnt, 4); uint8_t k[96]; while (cnt--) { rd(k, 96); mark(0); x25519(o, k, k + 32, k + 64); mark(1); } return 0; }
    if (mode == 'F') {                         /* constant-time test: whole reproduction for several SRAM images */
        uint32_t cnt; rd(&cnt, 4); rd(&rec, sizeof rec); uint8_t r[32]; while (cnt--) { rd(sram, n); platform_random(mask, sizeof mask); mark(0); int e = fe_reproduce(&rec, r, sram, n, mask); mark(1); mark(100 + e); } return 0; }
    return 0;
}
