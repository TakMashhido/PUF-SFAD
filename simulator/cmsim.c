/* cmsim: instruction-set simulation with a Cortex-M cycle model.
 *
 * Functional execution: Unicorn (QEMU TCG). Timing: per-instruction costs from the Arm
 * Technical Reference Manuals, zero-wait-state memory:
 *   M0+  DDI0484C table 3-1 (2-stage pipeline, single-cycle MULS)
 *   M3   DDI0337H table 3-1 (3-stage, UMULL 3-5 -> 5 charged, no data-dependent early exit)
 *   M4   DDI0439B table 3-1 (UMULL/UMAAL/MLA 1 cycle)
 * M3/M4 load pipelining: a load/store directly following another single load/store costs 1.
 *
 * usage: cmsim m0|m3|m4 image.bin  < input  > output
 * Host services through BKPT #n: 1 exit, 2 mark(r0=id), 3 read(r0=dst,r1=len)->r0,
 *   4 write(r0=src,r1=len), 5 stack paint, 6 stack report(r0=id), 7 pause, 8 resume counting
 * Marks and stack reports go to stderr as "M id cycles instructions" / "S id bytes".
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unicorn/unicorn.h>
#include <capstone/capstone.h>

#define FLASH 0x08000000u
#define FSZ   (2u<<20)
#define RAM   0x20000000u
#define RSZ   (2u<<20)
enum { M0, M3, M4 } core;
typedef struct { uint8_t base, taken_extra, kind, size; } ent;   /* kind: 1 cond-branch, 2 single ld/st, 3 IT-able */
static ent *tab; static csh cs; static uint64_t cyc, ins; static int paused;
static uint32_t next_seq; static int last_branch, last_mem; static uint8_t last_extra;
static uint32_t paint_top;

static int has(const char *s, const char *p) { return !strncmp(s, p, strlen(p)); }
static void classify(uc_engine *uc, uint32_t pc, ent *e) {
    uint8_t b[4]; uc_mem_read(uc, pc, b, 4);
    cs_insn *i; size_t n = cs_disasm(cs, b, 4, pc, 1, &i);
    e->base = 1; e->taken_extra = 0; e->kind = 3; e->size = 2;
    if (!n) return;
    const char *m = i->mnemonic; cs_arm *a = &i->detail->arm; e->size = i->size;
    int nreg = 0, pcw = 0;
    for (int k = 0; k < a->op_count; k++) if (a->operands[k].type == ARM_OP_REG) {
        nreg++; if (a->operands[k].reg == ARM_REG_PC) pcw = 1; }
    int refill = core == M0 ? 1 : 2;               /* P: pipeline refill, 1-3 on M3/M4, 2 charged */
    if (has(m, "push")) e->base = 1 + nreg;
    else if (has(m, "pop")) e->base = pcw ? (core == M0 ? 3 + nreg - 1 : 1 + nreg + refill) : 1 + nreg;
    else if (has(m, "ldm") || has(m, "stm") || has(m, "vldm") || has(m, "vstm") || has(m, "vpush") || has(m, "vpop")) {
        int c = nreg - 1; if (has(m, "vpush") || has(m, "vpop")) c = nreg; e->base = 1 + c + (pcw ? refill : 0); }
    else if (has(m, "ldrd") || has(m, "strd")) e->base = 3;
    else if (has(m, "ldr") || has(m, "str") || has(m, "vldr") || has(m, "vstr")) {
        e->base = 2 + (pcw && a->operands[0].reg == ARM_REG_PC ? refill : 0); e->kind = 2; }
    else if (has(m, "blx") || has(m, "bx")) e->base = 1 + refill;
    else if (!strcmp(m, "bl")) e->base = core == M0 ? 3 : 1 + refill;
    else if (has(m, "cbz") || has(m, "cbnz")) { e->kind = 1; e->taken_extra = refill; }
    else if (m[0] == 'b' && (m[1] == 0 || m[1] == '.' )) e->base = 1 + refill;
    else if (m[0] == 'b' && !has(m, "bic") && !has(m, "bfi") && !has(m, "bfc") && !has(m, "bkpt")) {
        e->kind = 1; e->taken_extra = refill; }
    else if (has(m, "umull") || has(m, "smull")) e->base = core == M3 ? 5 : 1;
    else if (has(m, "umlal") || has(m, "smlal") || has(m, "umaal")) e->base = core == M3 ? 7 : 1;
    else if (has(m, "mla") || has(m, "mls")) e->base = core == M3 ? 2 : 1;
    else if (has(m, "udiv") || has(m, "sdiv")) e->base = 12;
    else if (has(m, "dsb") || has(m, "dmb") || has(m, "isb") || has(m, "mrs") || has(m, "msr")) e->base = core == M0 ? 3 : 2;
    else if (pcw && has(m, "mov")) e->base = 1 + refill;
    cs_free(i, n);
}
static void on_code(uc_engine *uc, uint64_t a, uint32_t sz, void *u) {
    uint32_t pc = (uint32_t)a; if (pc < FLASH || pc >= FLASH + FSZ) return;
    ent *e = &tab[(pc - FLASH) >> 1]; if (!e->base) classify(uc, pc, e);
    if (last_branch && pc != next_seq && !paused) cyc += last_extra;
    last_branch = 0;
    if (!paused) {
        ins++;
        if (e->kind == 2 && last_mem && core != M0) cyc += e->base - 1; else cyc += e->base;
    }
    last_mem = e->kind == 2;
    if (e->kind == 1) { last_branch = 1; last_extra = e->taken_extra; next_seq = pc + e->size; }
}
static int quit;
static void on_intr(uc_engine *uc, uint32_t no, void *u) {
    uint32_t pc, r0, r1; uint16_t op;
    uc_reg_read(uc, UC_ARM_REG_PC, &pc); uc_reg_read(uc, UC_ARM_REG_R0, &r0); uc_reg_read(uc, UC_ARM_REG_R1, &r1);
    uc_mem_read(uc, pc, &op, 2);
    if ((op & 0xff00) != 0xbe00) { fprintf(stderr, "FAULT intr %u pc %08x\n", no, pc); quit = 2; uc_emu_stop(uc); return; }
    static uint8_t buf[RSZ];
    switch (op & 0xff) {
    case 1: quit = 1; uc_emu_stop(uc); break;
    case 2: fprintf(stderr, "M %u %llu %llu\n", r0, (unsigned long long)cyc, (unsigned long long)ins); break;
    case 3: { uint32_t n = fread(buf, 1, r1 < RSZ ? r1 : RSZ, stdin); uc_mem_write(uc, r0, buf, n); uc_reg_write(uc, UC_ARM_REG_R0, &n); break; }
    case 4: uc_mem_read(uc, r0, buf, r1); fwrite(buf, 1, r1, stdout); fflush(stdout); break;
    case 5: { uint32_t sp; uc_reg_read(uc, UC_ARM_REG_SP, &sp); paint_top = sp; memset(buf, 0xA5, 65536);
              uc_mem_write(uc, sp - 65536, buf, 65536); break; }
    case 6: { uc_mem_read(uc, paint_top - 65536, buf, 65536); uint32_t k = 0; while (k < 65536 && buf[k] == 0xA5) k++;
              fprintf(stderr, "S %u %u\n", r0, 65536 - k); break; }
    case 7: paused = 1; break;
    case 8: paused = 0; break;
    }
    pc = (pc + 2) | 1; if (!quit) uc_reg_write(uc, UC_ARM_REG_PC, &pc);
}
static bool on_bad(uc_engine *uc, uc_mem_type t, uint64_t a, int s, int64_t v, void *u) {
    uint32_t pc; uc_reg_read(uc, UC_ARM_REG_PC, &pc);
    fprintf(stderr, "FAULT mem %d addr %08llx pc %08x\n", t, (unsigned long long)a, pc); quit = 2; return false; }

int main(int c, char **v) {
    if (c < 3) return 2;
    core = !strcmp(v[1], "m0") ? M0 : !strcmp(v[1], "m3") ? M3 : M4;
    uc_engine *uc; uc_err er = uc_open(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS, &uc);
    if (er) { fprintf(stderr, "uc %s\n", uc_strerror(er)); return 2; }
    uc_ctl_set_cpu_model(uc, core == M0 ? UC_CPU_ARM_CORTEX_M0 : core == M3 ? UC_CPU_ARM_CORTEX_M3 : UC_CPU_ARM_CORTEX_M4);
    cs_open(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS, &cs); cs_option(cs, CS_OPT_DETAIL, CS_OPT_ON);
    tab = calloc(FSZ / 2, sizeof(ent));
    uc_mem_map(uc, FLASH, FSZ, UC_PROT_ALL); uc_mem_map(uc, RAM, RSZ, UC_PROT_ALL);
    FILE *f = fopen(v[2], "rb"); static uint8_t img[FSZ]; size_t n = fread(img, 1, FSZ, f); fclose(f);
    uc_mem_write(uc, FLASH, img, n);
    uint32_t sp = *(uint32_t *)img, pc = *(uint32_t *)(img + 4);
    uc_reg_write(uc, UC_ARM_REG_SP, &sp);
    uc_hook h1, h2, h3;
    uc_hook_add(uc, &h1, UC_HOOK_CODE, on_code, NULL, 1, 0);
    uc_hook_add(uc, &h2, UC_HOOK_INTR, on_intr, NULL, 1, 0);
    uc_hook_add(uc, &h3, UC_HOOK_MEM_INVALID, on_bad, NULL, 1, 0);
    er = uc_emu_start(uc, pc | 1, 0xffffffff, 0, 0);
    while (!quit && !er) { uc_reg_read(uc, UC_ARM_REG_PC, &pc); er = uc_emu_start(uc, pc | 1, 0xffffffff, 0, 0); }
    if (er && quit != 1) fprintf(stderr, "FAULT emu %s\n", uc_strerror(er));
    return quit == 1 ? 0 : 1;
}
