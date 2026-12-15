#pragma once
#include <cpp/pyc_bits.hpp>
#include "plusarg_common.hpp"

struct plusarg_tilelink_timeout {
  pyc::cpp::Wire<32> out;
  const std::uint32_t value =
      pyc_ext::plusarg_u32("tilelink_timeout=%d", 0);

  void eval() { out = pyc::cpp::Wire<32>(value); }
  void tick_sample() {}
  void tick_commit() {}
};
