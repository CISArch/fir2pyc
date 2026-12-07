#pragma once
#include <cpp/pyc_bits.hpp>

struct EICG_wrapper {
  pyc::cpp::Wire<1> in;
  pyc::cpp::Wire<1> test_en;
  pyc::cpp::Wire<1> en;
  pyc::cpp::Wire<1> out;

  void eval() {
    out = pyc::cpp::Wire<1>(
        (in.value() & (en.value() | test_en.value())) & 1ull);
  }
  void tick_sample() {}
  void tick_commit() {}
};
