/* Differential-pair fuzzy extractor: EDP bit selection + code offset + constant-time BCH. */
#ifndef FE_H
#define FE_H
#include <stdint.h>
#include <stddef.h>

#include "bch_params.h"
#ifndef FE_LAG
#define FE_LAG    2048                 /* pairing stride in cells, chosen by family calibration (E15) */
#endif
#define FE_BLOCKB (2 * FE_LAG / 8)     /* bytes of SRAM per pairing block */
#define FE_BITS   (255 * FE_BLOCKS)
#define FE_MSG    ((BCH_K + 7) / 8)
#define FE_GAPMAX (FE_BITS + 420)      /* gap bytes incl. 0xff escapes: covers 420*255 skipped pairs */
typedef struct {                       /* public record, stored in ordinary flash */
    uint8_t  magic[4], id[16];
    uint16_t gap_len, reserved;
    uint8_t  offset[FE_BLOCKS][32];    /* code offset P */
    uint8_t  pk[32];                   /* device static public key */
    uint8_t  kcv[16];                  /* key check value */
    uint8_t  gap[FE_GAPMAX];           /* selected-pair positions, gap coded */
} fe_record;
#define FE_RECORD_LEN(r) (offsetof(fe_record, gap) + (r)->gap_len)

void bch_encode(uint8_t cw[32], const uint8_t msg[FE_MSG]);
int  bch_decode(uint8_t msg[FE_MSG], const uint8_t cw[32]);           /* 1 ok, 0 uncorrectable; constant time */
int  bch_decode_w(uint8_t msg[FE_MSG], const uint8_t cw[32], uint32_t *weight); /* also returns corrected-bit count */
/* ref: first power-up image; unstable: OR of (ref ^ later enrolment images). Returns pairs scanned, 0 on failure. */
uint32_t fe_enroll(fe_record *r, uint8_t root[32], const uint8_t id[16], const uint8_t *ref,
                   const uint8_t *unstable, size_t bytes, const uint8_t *seed /* FE_BLOCKS*FE_MSG random bytes */);
/* masked decoding: mask is FE_BLOCKS*FE_MSG random bytes or NULL. Returns 1 on success. */
int  fe_reproduce(const fe_record *r, uint8_t root[32], const uint8_t *sram, size_t bytes, const uint8_t *mask);
int  fe_reproduce_w(const fe_record *r, uint8_t root[32], const uint8_t *sram, size_t bytes, const uint8_t *mask, uint8_t w[FE_BLOCKS]);

/* Sealed stability state: per pair one reference bit and one "still stable" bit, AEAD-sealed
 * in chunks of FE_SCHUNK pairs under HKDF(root, "seal" || generation). Lives in ordinary flash. */
#define FE_SCHUNK  1024u
#define FE_SCT     (FE_SCHUNK / 4 + 16)                         /* sealed bytes per chunk */
typedef struct { uint8_t magic[4]; uint32_t gen, epochs, chunks; } fe_seal_hdr;
#define FE_SEALED_LEN(region) (sizeof(fe_seal_hdr) + ((region) * 4 / FE_SCHUNK) * FE_SCT)
int  fe_seal_init(const uint8_t root[32], const uint8_t *ref, const uint8_t *unst, size_t region, uint8_t *out);
int  fe_accumulate(const uint8_t root[32], const uint8_t *sram, size_t region, const uint8_t *in, uint8_t *out);
/* re-enrolment from the accumulated state: new record and root, state resealed under the new root */
uint32_t fe_enroll_state(fe_record *r, uint8_t root_new[32], const uint8_t id[16], const uint8_t root_old[32],
                         size_t region, const uint8_t *in, uint8_t *out, const uint8_t *seed);
void fe_set_kcv(fe_record *r, const uint8_t root[32]);
#endif
