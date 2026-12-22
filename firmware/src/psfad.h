/* PUF-SFAD device side: Noise_KK_25519_AESGCM_SHA256 over a PUF-regenerated static key,
 * vendor-signed manifest, chunk-encrypted broadcast image. */
#ifndef PSFAD_H
#define PSFAD_H
#include "crypto.h"
#include "fe.h"
#define CHUNK 4096u
typedef struct { uint8_t magic[4]; uint8_t cls[4]; uint8_t version[4], size[4], chunk[4]; uint8_t hash[32]; } manifest; /* big-endian integers, 52 bytes */
#define M1_LEN (16 + 32 + 8 + 16)                    /* id, e, {version, nonce-free status}, tag */
#define M2_PT  (sizeof(manifest) + 64 + 32)          /* manifest, vendor signature, content key */
#define M2_LEN (32 + M2_PT + 16)
#define M2MM_PT (32 + 32)                            /* manifest multicast: manifest digest, content key */
#define M2MM_LEN (32 + M2MM_PT + 16)
#define M3_LEN (8 + 32 + 16)                         /* status, optional new static key, tag */
typedef struct { uint8_t ck[32], h[32], k[32]; uint32_t n; } noise_sym;
typedef struct {
    noise_sym ss; uint8_t sk[32], e[32], k_i2r[32]; const uint8_t *pk_server, *pk_vendor; /* 32 bytes X25519, 64 bytes P-256 */
    uint32_t counter; manifest m; uint8_t kfw[32];
    uint8_t w[FE_BLOCKS];                             /* decoder weights: health telemetry */
    uint8_t newpk[32]; uint8_t rotate;                /* pending static key after re-enrolment */
    uint8_t mm;                                       /* broadcast manifest verified (manifest multicast) */
} device;
enum { PS_OK = 0, PS_PUF = -1, PS_AUTH = -2, PS_SIG = -3, PS_ROLLBACK = -4, PS_IMAGE = -5, PS_STATE = -6 };
void platform_random(uint8_t *p, size_t n);
int  ps_finish_enrol(fe_record *r, const uint8_t root[32]);                 /* writes pk; root wiped by caller */
int  ps_boot(device *d, const fe_record *r, const uint8_t *sram, size_t n, uint32_t counter,
             const uint8_t *pk_server, const uint8_t *pk_vendor);
/* boot with optional in-field accumulation and re-enrolment: sealed_in/out may be NULL.
 * With rotate set, new_rec receives a fresh record whose public key is announced in M3. */
int  ps_boot_ex(device *d, const fe_record *r, const uint8_t *sram, size_t n, uint32_t counter,
                const uint8_t *pk_server, const uint8_t *pk_vendor, size_t region,
                const uint8_t *sealed_in, uint8_t *sealed_out, int rotate, fe_record *new_rec);
int  ps_m1(device *d, const fe_record *r, uint8_t out[M1_LEN]);
int  ps_m2(device *d, const uint8_t in[M2_LEN]);
/* manifest multicast: the signed manifest arrives once by broadcast and is checked before m2,
 * which then carries only the manifest digest and the content key */
int  ps_manifest(device *d, const manifest *m, const uint8_t sig[64]);
int  ps_m2mm(device *d, const uint8_t in[M2MM_LEN]);
/* ct: chunks of CHUNK bytes each followed by a 16-byte tag; pt may be flash staging area */
int  ps_image(device *d, const uint8_t *ct, uint8_t *pt);
void ps_m3(device *d, uint8_t out[M3_LEN]);
void ps_end(device *d);
int  ps_vendor_verify(const manifest *m, const uint8_t sig[64], const uint8_t pk[64]);
void ps_chunk_key(gcm_ctx *g, const uint8_t kfw[32], uint32_t idx);
#endif
