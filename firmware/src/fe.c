#include "fe.h"
#include "bch_tables.h"
#include "crypto.h"
#include <string.h>
#define L4 0x01010101u
#define LW ((BCH_T + 4) / 4)                                   /* words holding T+1 coefficients */

static uint32_t xt4(uint32_t v) { return ((v & 0x7f7f7f7f) << 1) ^ (((v >> 7) & L4) * 0x1d); }
static void basis(uint32_t cb[8], uint32_t c) { for (int i = 0; i < 8; i++) { cb[i] = c; c = xt4(c); } }
static inline uint32_t mulb(uint32_t v, const uint32_t cb[8]) {
    uint32_t r = 0; for (int i = 0; i < 8; i++) { r ^= (v & L4) * cb[i]; v >>= 1; } return r; }
static inline uint32_t mulk(uint32_t v, const uint8_t *a) {    /* times a public power of alpha */
    uint32_t r = 0; for (int i = 0; i < 8; i++) { r ^= (v & L4) * a[i]; v >>= 1; } return r; }
static uint32_t mul44(uint32_t a, uint32_t b) {
    uint32_t r = 0; for (int i = 7; i >= 0; i--) r = xt4(r) ^ (a & (((b >> i) & L4) * 255)); return r; }

void bch_encode(uint8_t cw[32], const uint8_t msg[FE_MSG]) {
    uint32_t s[BCH_RW] = {0};
    for (int i = BCH_K - 1; i >= 0; i--) {
        uint32_t m = -((s[BCH_RW-1] >> 31) ^ ((msg[i >> 3] >> (i & 7)) & 1));
        for (int w = BCH_RW - 1; w > 0; w--) s[w] = (s[w] << 1 | s[w-1] >> 31) ^ (m & bch_g[w]);
        s[0] = (s[0] << 1) ^ (m & bch_g[0]);
    }
    memset(cw, 0, 32);
    for (int i = 0; i < BCH_R; i++) { int p = i + BCH_PAD; cw[i >> 3] |= ((s[p >> 5] >> (p & 31)) & 1) << (i & 7); }
    for (int i = 0; i < BCH_K; i++) { int p = i + BCH_R; cw[p >> 3] |= ((msg[i >> 3] >> (i & 7)) & 1) << (p & 7); }
}

int bch_decode(uint8_t msg[FE_MSG], const uint8_t cw[32]) { uint32_t w; return bch_decode_w(msg, cw, &w); }
int bch_decode_w(uint8_t msg[FE_MSG], const uint8_t cw[32], uint32_t *weight) {
    uint8_t S[2*BCH_T + 1], idx[BCH_T]; uint8_t v[32];
    memset(S, 0, sizeof S); memset(idx, 0, sizeof idx); memcpy(v, cw, 32); v[31] &= 127;
    for (int i = 0; i < 255; i++) {                              /* odd syndromes; table index is public */
        uint8_t m = -((v[i >> 3] >> (i & 7)) & 1);
        for (int j = 0; j < BCH_T; j++) {
            S[2*j + 1] ^= m & gf_alog[idx[j]];
            uint32_t n = idx[j] + 2*j + 1; n -= 255 & -(uint32_t)(n >= 255); idx[j] = n; }
    }
    for (int j = 1; j <= BCH_T; j++) S[2*j] = mul44(S[j], S[j]);
    /* inversion-free Berlekamp-Massey, two steps per iteration (binary code) */
    uint32_t lam[LW] = {1}, B[LW] = {1}, g = 1; int32_t k = 0;
    for (int r = 0; r < 2*BCH_T; r += 2) {
        uint32_t acc = 0, cg[8], cd[8];
        for (int w = 0; w < LW; w++) { uint32_t q = 0;
            for (int l = 0; l < 4; l++) { int s = r + 1 - (4*w + l); if (s > 0) q |= (uint32_t)S[s] << (8*l); }
            acc ^= mul44(lam[w], q); }
        acc ^= acc >> 16; uint32_t d = (acc ^ acc >> 8) & 255;
        uint32_t nz = -((d + 255) >> 8), c = nz & ~(uint32_t)(k >> 31), prev = 0, prev2 = 0;
        basis(cg, g); basis(cd, d);
        for (int w = 0; w < LW; w++) {
            uint32_t xb = B[w] << 8 | prev; prev = B[w] >> 24;
            uint32_t nl = mulb(lam[w], cg) ^ mulb(xb, cd), nb = (lam[w] & c) | (xb & ~c);
            lam[w] = nl; B[w] = nb << 8 | prev2; prev2 = nb >> 24; }
        g = (d & c) | (g & ~c); k = (int32_t)(((uint32_t)~k & c) | ((uint32_t)(k + 1) & ~c)) + 1;
    }
    /* Chien search, four positions per step: error at i iff Lambda(alpha^-i) = 0 */
    uint32_t Tm[BCH_T + 1];
    for (int j = 0; j <= BCH_T; j++) { uint32_t cb[8], p = 0; basis(cb, (lam[j >> 2] >> (8*(j & 3))) & 255);
        for (int l = 0; l < 4; l++) p |= (uint32_t)gf_alog[(255 - (l*j) % 255) % 255] << (8*l);
        Tm[j] = mulb(p, cb); }
    uint32_t cnt = 0;
    for (int i = 0; i < 256; i += 4) {
        uint32_t x = Tm[0];
        for (int j = 1; j <= BCH_T; j++) { x ^= Tm[j]; Tm[j] = mulk(Tm[j], gf_alog + (255 - (4*j) % 255) % 255); }
        uint32_t z = ((((x & 0x7f7f7f7f) + 0x7f7f7f7f) | x) >> 7 & L4) ^ L4;
        if (i == 252) z &= 0x00ffffff;
        cnt += (z * L4) >> 24;
        v[i >> 3] ^= ((z | z >> 7 | z >> 14 | z >> 21) & 15) << (i & 4);
    }
    uint8_t chk[32];
    for (int i = 0; i < FE_MSG; i++) msg[i] = 0;
    for (int i = 0; i < BCH_K; i++) { int p = i + BCH_R; msg[i >> 3] |= ((v[p >> 3] >> (p & 7)) & 1) << (i & 7); }
    bch_encode(chk, msg);                                        /* re-encoding check */
    int ok = ct_eq(chk, v, 32);
    *weight = cnt & -(uint32_t)ok;
    wipe(S, sizeof S); wipe(lam, sizeof lam); wipe(Tm, sizeof Tm); wipe(v, sizeof v); wipe(chk, sizeof chk);
    return ok;
}

static void root_key(const fe_record *r, uint8_t root[32], const uint8_t *s, size_t n) {
    uint8_t salt[32]; sha256_ctx c;                              /* binds every public field used below */
    sha256_init(&c); sha256_update(&c, r, offsetof(fe_record, pk)); sha256_update(&c, r->gap, r->gap_len); sha256_final(&c, salt);
    hkdf_extract(root, salt, 32, s, n);
}
void fe_set_kcv(fe_record *r, const uint8_t root[32]) { uint8_t t[32]; hkdf_expand1(t, root, "kcv", 3); memcpy(r->kcv, t, 16); }

/* pair p: cell (block*FE_BLOCKB + (p%FE_LAG)/8, bit) and its partner FE_LAG/8 bytes above */
static uint32_t cell(const uint8_t *m, uint32_t p) { return (m[p / FE_LAG * FE_BLOCKB + (p % FE_LAG >> 3)] >> (7 - (p & 7))) & 1; }
#define PARTNER (FE_LAG / 8)

uint32_t fe_enroll(fe_record *r, uint8_t root[32], const uint8_t id[16], const uint8_t *ref,
                   const uint8_t *unst, size_t bytes, const uint8_t *seed) {
    uint32_t np = bytes / FE_BLOCKB * FE_LAG, p = 0, run = 0, g = 0;
    memcpy(r->magic, "PSF2", 4); memcpy(r->id, id, 16); r->reserved = 0;
    for (int b = 0; b < FE_BLOCKS; b++) {
        bch_encode(r->offset[b], seed + b*FE_MSG);
        for (int i = 0; i < 255; p++) {
            if (p >= np) return 0;
            uint32_t a = cell(ref, p), sel = (a ^ cell(ref + PARTNER, p)) & ~(cell(unst, p) | cell(unst + PARTNER, p)) & 1;
            if (!sel) { if (++run == 255) { if (g >= FE_GAPMAX) return 0; r->gap[g++] = 255; run = 0; } continue; }
            if (g >= FE_GAPMAX) return 0;
            r->gap[g++] = run; run = 0; r->offset[b][i >> 3] ^= a << (i & 7); i++;
        }
    }
    r->gap_len = g;
    uint8_t s[FE_BLOCKS*FE_MSG]; memcpy(s, seed, sizeof s);
    for (int b = 0; b < FE_BLOCKS; b++) if (BCH_K & 7) s[b*FE_MSG + FE_MSG-1] &= (1 << (BCH_K & 7)) - 1;
    root_key(r, root, s, sizeof s); wipe(s, sizeof s);
    fe_set_kcv(r, root);
    return p;
}

int fe_reproduce(const fe_record *r, uint8_t root[32], const uint8_t *sram, size_t bytes, const uint8_t *mask) { uint8_t w[FE_BLOCKS]; return fe_reproduce_w(r, root, sram, bytes, mask, w); }
int fe_reproduce_w(const fe_record *r, uint8_t root[32], const uint8_t *sram, size_t bytes, const uint8_t *mask, uint8_t wt[FE_BLOCKS]) {
    uint32_t np = bytes / FE_BLOCKB * FE_LAG, p = 0, g = 0, bw; int ok = 1;
    uint8_t s[FE_BLOCKS*FE_MSG], w[32], m[32], t[32];
    if (memcmp(r->magic, "PSF2", 4) || r->gap_len > FE_GAPMAX) return 0;
    for (int b = 0; b < FE_BLOCKS; b++) {
        memcpy(w, r->offset[b], 32);
        if (mask) { bch_encode(m, mask + b*FE_MSG); for (int i = 0; i < 32; i++) w[i] ^= m[i]; }
        for (int i = 0; i < 255; i++) {
            uint8_t q; do { if (g >= r->gap_len) return 0; q = r->gap[g++]; p += q; } while (q == 255);
            if (p >= np) return 0;
            w[i >> 3] ^= cell(sram, p++) << (i & 7); }
        ok &= bch_decode_w(s + b*FE_MSG, w, &bw); wt[b] = bw;
        if (mask) for (int i = 0; i < FE_MSG; i++) s[b*FE_MSG + i] ^= mask[b*FE_MSG + i];
        if (BCH_K & 7) s[b*FE_MSG + FE_MSG-1] &= (1 << (BCH_K & 7)) - 1;
    }
    root_key(r, root, s, sizeof s);
    hkdf_expand1(t, root, "kcv", 3); ok &= ct_eq(t, r->kcv, 16);     /* single failure outcome */
    for (int i = 0; i < 32; i++) root[i] &= -(uint8_t)ok;
    wipe(s, sizeof s); wipe(w, sizeof w); wipe(t, sizeof t);
    return ok;
}

/* ------------------------------------------------------------ sealed stability state */
static void seal_key(gcm_ctx *g, const uint8_t root[32], uint32_t gen, uint32_t chunk) {
    uint8_t info[12], k[32]; memcpy(info, "seal", 4);
    for (int i = 0; i < 4; i++) { info[4 + i] = gen >> (24 - 8*i); info[8 + i] = chunk >> (24 - 8*i); }
    hkdf_expand1(k, root, info, 12); gcm_init(g, k); wipe(k, 32); }
static const uint8_t zero_iv[12];
static int open_chunk(const uint8_t root[32], const fe_seal_hdr *h, uint32_t c, const uint8_t *in, uint8_t pt[FE_SCHUNK / 4]) {
    gcm_ctx g; seal_key(&g, root, h->gen, c);
    int ok = gcm_open(&g, zero_iv, (const uint8_t *)h, sizeof *h, in + sizeof *h + c * FE_SCT, FE_SCHUNK / 4, pt); wipe(&g, sizeof g); return ok; }
static void seal_chunk(const uint8_t root[32], const fe_seal_hdr *h, uint32_t c, const uint8_t pt[FE_SCHUNK / 4], uint8_t *out) {
    gcm_ctx g; seal_key(&g, root, h->gen, c); gcm_seal(&g, zero_iv, (const uint8_t *)h, sizeof *h, pt, FE_SCHUNK / 4, out + sizeof *h + c * FE_SCT); wipe(&g, sizeof g); }
/* chunk plaintext: bytes 0..127 reference bit x of each pair, bytes 128..255 "stable so far" */
#define XB(pt, i)  ((pt[(i) >> 3] >> ((i) & 7)) & 1)
#define CB(pt, i)  ((pt[128 + ((i) >> 3)] >> ((i) & 7)) & 1)

int fe_seal_init(const uint8_t root[32], const uint8_t *ref, const uint8_t *unst, size_t region, uint8_t *out) {
    fe_seal_hdr h = { {'P','S','S','T'}, 1, 0, (uint32_t)(region * 4 / FE_SCHUNK) }; uint8_t pt[FE_SCHUNK / 4];
    for (uint32_t c = 0; c < h.chunks; c++) {
        memset(pt, 0, sizeof pt);
        for (uint32_t i = 0; i < FE_SCHUNK; i++) { uint32_t p = c * FE_SCHUNK + i, a = cell(ref, p);
            uint32_t st = (a ^ cell(ref + PARTNER, p)) & ~(cell(unst, p) | cell(unst + PARTNER, p)) & 1;
            pt[i >> 3] |= a << (i & 7); pt[128 + (i >> 3)] |= st << (i & 7); }
        seal_chunk(root, &h, c, pt, out);
    }
    memcpy(out, &h, sizeof h); wipe(pt, sizeof pt); return 1;
}
int fe_accumulate(const uint8_t root[32], const uint8_t *sram, size_t region, const uint8_t *in, uint8_t *out) {
    fe_seal_hdr h, n; uint8_t pt[FE_SCHUNK / 4]; memcpy(&h, in, sizeof h);
    if (memcmp(h.magic, "PSST", 4) || h.chunks != region * 4 / FE_SCHUNK) return 0;
    n = h; n.gen++; n.epochs++;
    for (uint32_t c = 0; c < h.chunks; c++) {
        if (!open_chunk(root, &h, c, in, pt)) { wipe(pt, sizeof pt); return 0; }
        for (uint32_t i = 0; i < FE_SCHUNK; i++) { uint32_t p = c * FE_SCHUNK + i, x = XB(pt, i);
            uint32_t keep = ~(cell(sram, p) ^ x) & (cell(sram, p) ^ cell(sram + PARTNER, p)) & 1;   /* same value, still opposite */
            pt[128 + (i >> 3)] &= ~((~keep & 1) << (i & 7)); }
        seal_chunk(root, &n, c, pt, out);
    }
    memcpy(out, &n, sizeof n); wipe(pt, sizeof pt); return 1;
}
uint32_t fe_enroll_state(fe_record *r, uint8_t root_new[32], const uint8_t id[16], const uint8_t root_old[32],
                         size_t region, const uint8_t *in, uint8_t *out, const uint8_t *seed) {
    fe_seal_hdr h, n; uint8_t pt[FE_SCHUNK / 4]; memcpy(&h, in, sizeof h);
    if (memcmp(h.magic, "PSST", 4) || h.chunks != region * 4 / FE_SCHUNK) return 0;
    memcpy(r->magic, "PSF2", 4); memcpy(r->id, id, 16); r->reserved = 0;
    uint32_t p = 0, run = 0, g = 0, c = ~0u; int b = 0, i = 0;
    bch_encode(r->offset[0], seed);
    while (b < FE_BLOCKS) {
        if (p / FE_SCHUNK != c) { c = p / FE_SCHUNK; if (c >= h.chunks || !open_chunk(root_old, &h, c, in, pt)) { wipe(pt, sizeof pt); return 0; } }
        uint32_t k = p % FE_SCHUNK;
        if (!CB(pt, k)) { p++; if (++run == 255) { if (g >= FE_GAPMAX) return 0; r->gap[g++] = 255; run = 0; } continue; }
        if (g >= FE_GAPMAX) return 0;
        r->gap[g++] = run; run = 0; r->offset[b][i >> 3] ^= XB(pt, k) << (i & 7); p++;
        if (++i == 255) { i = 0; if (++b < FE_BLOCKS) bch_encode(r->offset[b], seed + b * FE_MSG); }
    }
    r->gap_len = g;
    uint8_t s[FE_BLOCKS*FE_MSG]; memcpy(s, seed, sizeof s);
    for (int q = 0; q < FE_BLOCKS; q++) if (BCH_K & 7) s[q*FE_MSG + FE_MSG-1] &= (1 << (BCH_K & 7)) - 1;
    root_key(r, root_new, s, sizeof s); wipe(s, sizeof s); fe_set_kcv(r, root_new);
    n = h; n.gen = 1; n.epochs = 0;                              /* reseal the same evidence under the new root */
    for (c = 0; c < h.chunks; c++) { if (!open_chunk(root_old, &h, c, in, pt)) { wipe(pt, sizeof pt); return 0; } seal_chunk(root_new, &n, c, pt, out); }
    memcpy(out, &n, sizeof n); wipe(pt, sizeof pt); return p;
}
