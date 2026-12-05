#include "Vissue_window.h"
#include "verilated.h"
#include <array>
#include <fstream>
#include <iostream>
#include <stdexcept>

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    if (argc != 2) return 2;
    std::ifstream input(argv[1]);
    if (!input) return 2;
    Vissue_window dut;
    dut.clk = 0;
    dut.reset = 1;
    dut.push_valid = 0;
    dut.accept = 0;
    dut.entry_ready = 0;
    dut.push_regs = 0;
    dut.push_mask = 0;
    dut.push_kind = 0;
    dut.eval();
    dut.clk = 1; dut.eval();
    dut.clk = 0; dut.eval();
    unsigned long cycle = 0;
    std::array<unsigned, 15> row{};
    while (input >> row[0]) {
        for (unsigned i = 1; i < row.size(); ++i)
            if (!(input >> row[i])) throw std::runtime_error("truncated vector");
        dut.reset = row[0]; dut.push_valid = row[1]; dut.accept = row[2];
        dut.push_regs = row[3]; dut.push_mask = row[4]; dut.push_kind = row[5];
        dut.entry_ready = row[6]; dut.eval();
        auto check = [&](const char* name, unsigned actual, unsigned expected) {
            if (actual != expected) {
                std::cerr << "FAIL cycle=" << cycle << " signal=" << name
                          << " actual=" << actual << " expected=" << expected << '\n';
                return false;
            }
            return true;
        };
        if (!check("occupancy", dut.occupancy, row[13])
            || !check("push_ready", dut.push_ready, row[7])
            || !check("selected_valid", dut.selected_valid, row[8])) return 1;
        if (row[8] && (!check("selected_index", dut.selected_index, row[9])
            || !check("selected_regs", dut.selected_regs, row[10])
            || !check("selected_mask", dut.selected_mask, row[11])
            || !check("selected_kind", dut.selected_kind, row[12]))) return 1;
        dut.clk = 1; dut.eval();
        if (!check("next_occupancy", dut.occupancy, row[14])) return 1;
        dut.clk = 0; dut.eval();
        ++cycle;
    }
    if (!input.eof() || cycle == 0) return 2;
    dut.final();
    std::cout << "PASS: reference comparison " << cycle << " cycles\n";
    return 0;
}
