#include <vx_spawn2.h>
#include "common.h"

// The existing demo host checks every result against src0 + src1. Floating
// moves preserve all input bits, including NaNs and large integer patterns.
__kernel void kernel_main(kernel_arg_t* __UNIFORM__ arg) {
    auto src0 = reinterpret_cast<const TYPE*>(arg->src0_addr);
    auto src1 = reinterpret_cast<const TYPE*>(arg->src1_addr);
    auto dst = reinterpret_cast<TYPE*>(arg->dst_addr);
    const size_t x = blockIdx.x * blockDim.x + threadIdx.x;
    for (size_t n = 0; n < arg->task_size; ++n) {
        const size_t index = x * arg->task_size + n;
        TYPE lhs, rhs, recovered, zero, sum;
        float fp;
        if (threadIdx.x & 1) {
            // Independent integer XOR may pass the blocked FP move. The
            // dependent FMV.X.W must still wait for that move's FP result.
            asm volatile(
                "lw %[lhs], 0(%[src0])\n\t"
                "fmv.w.x %[fp], %[lhs]\n\t"
                "xor %[zero], %[dst], %[dst]\n\t"
                "fmv.x.w %[recovered], %[fp]\n\t"
                "lw %[rhs], 0(%[src1])\n\t"
                "add %[sum], %[recovered], %[rhs]\n\t"
                "or %[sum], %[sum], %[zero]\n\t"
                "sw %[sum], 0(%[dst])"
                : [lhs] "=&r"(lhs), [rhs] "=&r"(rhs), [fp] "=&f"(fp),
                  [recovered] "=&r"(recovered), [zero] "=&r"(zero), [sum] "=&r"(sum)
                : [src0] "r"(src0 + index), [src1] "r"(src1 + index), [dst] "r"(dst + index)
                : "memory");
        } else {
            // WAR: the XOR must not overwrite lhs before the older FP move
            // reads it. Its converted output is used in the checked answer.
            asm volatile(
                "lw %[lhs], 0(%[src0])\n\t"
                "fmv.w.x %[fp], %[lhs]\n\t"
                "xor %[lhs], %[dst], %[dst]\n\t"
                "fmv.x.w %[recovered], %[fp]\n\t"
                "lw %[rhs], 0(%[src1])\n\t"
                "add %[sum], %[recovered], %[rhs]\n\t"
                "or %[sum], %[sum], %[lhs]\n\t"
                "sw %[sum], 0(%[dst])"
                : [lhs] "=&r"(lhs), [rhs] "=&r"(rhs), [fp] "=&f"(fp),
                  [recovered] "=&r"(recovered), [sum] "=&r"(sum)
                : [src0] "r"(src0 + index), [src1] "r"(src1 + index), [dst] "r"(dst + index)
                : "memory");
        }
    }
}
