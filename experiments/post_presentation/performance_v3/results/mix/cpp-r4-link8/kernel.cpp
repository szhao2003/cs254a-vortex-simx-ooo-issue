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
        uint32_t value = src0[index] + src1[index];
        for (uint32_t round = 0; round < 4; ++round) {
            hash ^= hash >> 13;
            hash *= 16777619u;
            hash ^= hash >> 16;
        }
        dst[index] = value ^ hash;
    }
}
