#ifndef CRYPTO_H
#define CRYPTO_H
#include <stdint.h>
#include <stddef.h>
typedef struct { uint32_t h[8]; uint64_t len; uint8_t buf[64]; uint32_t n; } sha256_ctx;
void sha256_init(sha256_ctx *c);
void sha256_update(sha256_ctx *c, const void *d, size_t n);
void sha256_final(sha256_ctx *c, uint8_t out[32]);
void sha256(uint8_t out[32], const void *d, size_t n);
typedef struct { sha256_ctx i, o; } hmac_ctx;
void hmac_init(hmac_ctx *c, const uint8_t *k, size_t kn);
void hmac_final(hmac_ctx *c, uint8_t out[32]);
void hmac_sha256(uint8_t out[32], const uint8_t *k, size_t kn, const void *d, size_t n);
/* RFC 5869 with one output block (32 bytes). */
void hkdf_extract(uint8_t prk[32], const uint8_t *salt, size_t sn, const uint8_t *ikm, size_t in);
void hkdf_expand1(uint8_t out[32], const uint8_t prk[32], const void *info, size_t n);

typedef struct { uint32_t rk[60]; uint32_t H[16][4]; } gcm_ctx;       /* AES-256-GCM */
void aes256_init(uint32_t rk[60], const uint8_t key[32]);
void aes256_enc(const uint32_t rk[60], const uint8_t in[16], uint8_t out[16]);
void gcm_init(gcm_ctx *c, const uint8_t key[32]);
void gcm_tag(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an,
             const uint8_t *ct, size_t n, uint8_t tag[16]);
void gcm_ctr(const gcm_ctx *c, const uint8_t iv[12], uint32_t first_block, const uint8_t *in, uint8_t *out, size_t n);
void gcm_seal(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an, const uint8_t *pt, size_t n, uint8_t *ct_tag);
int  gcm_open(const gcm_ctx *c, const uint8_t iv[12], const uint8_t *ad, size_t an, const uint8_t *ct_tag, size_t n, uint8_t *pt);

/* Constant-time X25519 for cores without a constant-time 32x32->64 multiplier.
 * blind: 32 random bytes for projective-coordinate randomisation, or NULL. */
void x25519(uint8_t out[32], const uint8_t k[32], const uint8_t u[32], const uint8_t *blind);
void x25519_base(uint8_t out[32], const uint8_t k[32], const uint8_t *blind);

int  ct_eq(const void *a, const void *b, size_t n);   /* 1 if equal */
void wipe(void *p, size_t n);
#endif
