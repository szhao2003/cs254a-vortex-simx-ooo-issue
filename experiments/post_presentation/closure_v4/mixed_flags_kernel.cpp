#include <vx_spawn2.h>
#include "common.h"

// Active lanes check the warp-level FCSR; host checks every output.
__kernel void kernel_main(kernel_arg_t* __UNIFORM__ arg) {
  auto a = reinterpret_cast<const TYPE*>(arg->src0_addr);
  auto b = reinterpret_cast<const TYPE*>(arg->src1_addr);
  auto out = reinterpret_cast<TYPE*>(arg->dst_addr);
  size_t x = blockIdx.x * blockDim.x + threadIdx.x;
  for (size_t j=0; j<arg->task_size; ++j) {
    size_t i=x*arg->task_size+j;
    uint32_t saved, flags, rounding, rdn, rup, errors=0;
    float dz, nv, of, exact;
    const float one=1.0f, zero=0.0f, huge=0x1.fffffep127f, two=2.0f, half=1.5f;
    asm volatile("csrr %0, fcsr" : "=r"(saved) :: "memory");
    asm volatile(
      "csrw fflags, zero\n\t"
      "fdiv.s %[dz], %[one], %[zero], rne\n\t"
      "fdiv.s %[nv], %[zero], %[zero], rne\n\t"
      "fmul.s %[of], %[huge], %[two], rne\n\t"
      "fadd.s %[exact], %[one], %[two], rne\n\t"
      "csrr %[flags], fflags\n\t"
      : [dz] "=&f"(dz), [nv] "=&f"(nv), [of] "=&f"(of),
        [exact] "=&f"(exact), [flags] "=&r"(flags)
      : [one] "f"(one), [zero] "f"(zero), [huge] "f"(huge), [two] "f"(two)
      : "memory");
    errors |= (flags != 0x1d) ? 1 : 0; // NV|DZ|OF|NX, no UF.
    errors |= (exact != 3.0f) ? 2 : 0;
    asm volatile(
      "csrwi frm, 2\n\t"
      "fcvt.w.s %[rdn], %[half], dyn\n\t"
      "csrwi frm, 3\n\t"
      "fcvt.w.s %[rup], %[half], dyn\n\t"
      "csrr %[rounding], frm\n\t"
      : [rdn] "=&r"(rdn), [rup] "=&r"(rup), [rounding] "=&r"(rounding)
      : [half] "f"(half) : "memory");
    errors |= (rdn != 1 || rup != 2 || rounding != 3) ? 4 : 0;
    // Masked paths exercise independent flags under divergent lane masks.
    if (i & 1) {
      asm volatile("csrw fflags, zero\n\tfdiv.s %0, %2, %3, rne\n\tcsrr %1, fflags"
        : "=&f"(dz), "=&r"(flags) : "f"(one), "f"(zero) : "memory");
      errors |= (flags != 8) ? 8 : 0;
    } else {
      asm volatile("csrw fflags, zero\n\tfdiv.s %0, %2, %2, rne\n\tcsrr %1, fflags"
        : "=&f"(nv), "=&r"(flags) : "f"(zero) : "memory");
      errors |= (flags != 16) ? 16 : 0;
    }
    float numerator=(x & 1) ? one : zero;
    asm volatile("csrw fflags, zero\n\tfdiv.s %0, %2, %3, rne\n\tcsrr %1, fflags"
      : "=&f"(dz), "=&r"(flags) : "f"(numerator), "f"(zero) : "memory");
    errors |= (flags != 0x18) ? 64 : 0; // Shared warp FFLAGS must collect NV|DZ.
    asm volatile("csrw fcsr, %1\n\tcsrr %0, fcsr" : "=&r"(flags) : "r"(saved) : "memory");
    errors |= (flags != saved) ? 32 : 0;
    out[i]=a[i]+b[i]+errors;
  }
}
