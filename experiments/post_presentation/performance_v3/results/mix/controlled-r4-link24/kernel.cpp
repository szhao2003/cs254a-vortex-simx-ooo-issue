#include <vx_spawn2.h>
#include "common.h"
__kernel void kernel_main(kernel_arg_t* __UNIFORM__ arg) {
    auto src0 = reinterpret_cast<const uint32_t*>(arg->src0_addr);
    auto src1 = reinterpret_cast<const uint32_t*>(arg->src1_addr);
    auto dst = reinterpret_cast<uint32_t*>(arg->dst_addr);
    const size_t x = blockIdx.x * blockDim.x + threadIdx.x;
    for (size_t i=0; i<arg->task_size; ++i) {
        const size_t index=x*arg->task_size+i;
        uint32_t hash=uint32_t(index)^0x9e3779b9u;
        uint32_t lhs, rhs, sum, tmp;
        asm volatile(
            "lw %[lhs], 0(%[src0])\n\t"
            "lw %[rhs], 0(%[src1])\n\t"
            "add %[sum], %[lhs], %[rhs]\n\t"
            "srli %[tmp], %[hash], 13\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "mul %[hash], %[hash], %[prime]\n\t"
            "srli %[tmp], %[hash], 16\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "srli %[tmp], %[hash], 13\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "mul %[hash], %[hash], %[prime]\n\t"
            "srli %[tmp], %[hash], 16\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "srli %[tmp], %[hash], 13\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "mul %[hash], %[hash], %[prime]\n\t"
            "srli %[tmp], %[hash], 16\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "srli %[tmp], %[hash], 13\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "mul %[hash], %[hash], %[prime]\n\t"
            "srli %[tmp], %[hash], 16\n\t"
            "xor %[hash], %[hash], %[tmp]\n\t"
            "xor %[sum], %[sum], %[hash]\n\t"
            "sw %[sum], 0(%[dst])\n\t"
            : [lhs] "=&r"(lhs), [rhs] "=&r"(rhs), [sum] "=&r"(sum), [tmp] "=&r"(tmp), [hash] "+&r"(hash)
            : [src0] "r"(src0 + index), [src1] "r"(src1 + index), [dst] "r"(dst + index), [prime] "r"(16777619u)
            : "memory");
    }
}
