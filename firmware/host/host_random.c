#include "psfad.h"
#include <sys/random.h>
#include <string.h>
#include <stddef.h>
void platform_random(uint8_t *p, size_t n) { while (n) { ssize_t k = getrandom(p, n, 0); if (k > 0) { p += k; n -= k; } } }
/* helpers for ctypes */
size_t sz_device(void) { return sizeof(device); } size_t sz_record(void) { return sizeof(fe_record); }
size_t off_weights(void) { return offsetof(device, w); } size_t fe_sealed_len(size_t region) { return FE_SEALED_LEN(region); }
int bch_trial(const uint8_t *msgs, const uint8_t *errs, size_t n, uint8_t *ok) {   /* n codewords; errs: 32 bytes each */
    int good = 0; for (size_t i = 0; i < n; i++) { uint8_t c[32], m[FE_MSG], k[FE_MSG]; memcpy(k, msgs + i*FE_MSG, FE_MSG); if (BCH_K & 7) k[FE_MSG-1] &= (1 << (BCH_K & 7)) - 1;
        bch_encode(c, k); for (int j = 0; j < 32; j++) c[j] ^= errs[i*32 + j];
        ok[i] = bch_decode(m, c) ? (memcmp(m, k, FE_MSG) ? 2 : 1) : 0; good += ok[i] == 1; } return good; }
