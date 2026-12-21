#include <stdint.h>
extern uint32_t _sdata, _edata, _sidata, _sbss, _ebss, _estack; int main(void);
__attribute__((noreturn)) void Reset_Handler(void) {
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata; ) *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss; ) *d++ = 0;
    main(); __asm volatile("bkpt #1"); for (;;); }
__attribute__((section(".isr_vector"), used)) const void *vec[] = { &_estack, (void *)Reset_Handler };
