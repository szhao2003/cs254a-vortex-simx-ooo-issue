#include <vx_spawn2.h>
#include "common.h"

__kernel void kernel_main(kernel_arg_t* __UNIFORM__ arg) {
    auto src0 = reinterpret_cast<const TYPE*>(arg->src0_addr);
    auto src1 = reinterpret_cast<const TYPE*>(arg->src1_addr);
    auto dst = reinterpret_cast<TYPE*>(arg->dst_addr);
    const size_t x = blockIdx.x * blockDim.x + threadIdx.x;
    const size_t start = x * arg->task_size;
    for (size_t i = 0; i < arg->task_size; ++i) {
        const size_t index = start + i;
        TYPE lhs, rhs, sum, work0, work1, work2, work3, work4, work5, work6, work7, work8, work9, work10, work11;
        asm volatile(
            "lw %[lhs], 0(%[src0])\n\t"
            "lw %[rhs], 0(%[src1])\n\t"
            "add %[sum], %[lhs], %[rhs]\n\t"
            "xor %[work0], %[src0], %[src0]\n\t"
            "xor %[work1], %[src0], %[src0]\n\t"
            "xor %[work2], %[src0], %[src0]\n\t"
            "xor %[work3], %[src0], %[src0]\n\t"
            "xor %[work4], %[src0], %[src0]\n\t"
            "xor %[work5], %[src0], %[src0]\n\t"
            "xor %[work6], %[src0], %[src0]\n\t"
            "xor %[work7], %[src0], %[src0]\n\t"
            "xor %[work8], %[src0], %[src0]\n\t"
            "xor %[work9], %[src0], %[src0]\n\t"
            "xor %[work10], %[src0], %[src0]\n\t"
            "xor %[work11], %[src0], %[src0]\n\t"
            "addi %[sum], %[sum], 0\n\t"
            "addi %[sum], %[sum], 0\n\t"
            "addi %[sum], %[sum], 0\n\t"
            "addi %[sum], %[sum], 0\n\t"
            "or %[sum], %[sum], %[work0]\n\t"
            "or %[sum], %[sum], %[work1]\n\t"
            "or %[sum], %[sum], %[work2]\n\t"
            "or %[sum], %[sum], %[work3]\n\t"
            "or %[sum], %[sum], %[work4]\n\t"
            "or %[sum], %[sum], %[work5]\n\t"
            "or %[sum], %[sum], %[work6]\n\t"
            "or %[sum], %[sum], %[work7]\n\t"
            "or %[sum], %[sum], %[work8]\n\t"
            "or %[sum], %[sum], %[work9]\n\t"
            "or %[sum], %[sum], %[work10]\n\t"
            "or %[sum], %[sum], %[work11]\n\t"
            "sw %[sum], 0(%[dst])\n\t"
            : [lhs] "=&r"(lhs), [rhs] "=&r"(rhs), [sum] "=&r"(sum), [work0] "=&r"(work0), [work1] "=&r"(work1), [work2] "=&r"(work2), [work3] "=&r"(work3), [work4] "=&r"(work4), [work5] "=&r"(work5), [work6] "=&r"(work6), [work7] "=&r"(work7), [work8] "=&r"(work8), [work9] "=&r"(work9), [work10] "=&r"(work10), [work11] "=&r"(work11)
            : [src0] "r"(src0 + index), [src1] "r"(src1 + index),
              [dst] "r"(dst + index)
            : "memory");
    }
}
