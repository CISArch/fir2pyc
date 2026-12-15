#pragma once
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>

namespace pyc_ext {

inline std::uint32_t parse_u32(const char *s, std::uint32_t dflt) {
  if (!s || !*s) return dflt;
  char *end = nullptr;
  unsigned long long v = std::strtoull(s, &end, 0);
  if (end == s) return dflt;
  return static_cast<std::uint32_t>(v);
}

inline std::string plusarg_name(const char *fmt) {
  const char *eq = std::strchr(fmt, '=');
  return std::string(fmt, eq ? static_cast<std::size_t>(eq - fmt)
                             : std::strlen(fmt));
}

inline std::string env_name(const std::string &name) {
  std::string out = "PYC_PLUSARG_";
  for (char c : name)
    out += std::isalnum(static_cast<unsigned char>(c))
               ? static_cast<char>(std::toupper(static_cast<unsigned char>(c)))
               : '_';
  return out;
}

inline std::uint32_t plusarg_u32(const char *fmt, std::uint32_t dflt) {
  const std::string name = plusarg_name(fmt);
  if (const char *env = std::getenv(env_name(name).c_str()))
    return parse_u32(env, dflt);

  std::ifstream in("/proc/self/cmdline", std::ios::binary);
  if (!in) return dflt;
  std::string all((std::istreambuf_iterator<char>(in)),
                  std::istreambuf_iterator<char>());
  const std::string prefix = "+" + name + "=";
  std::size_t pos = 0;
  while (pos < all.size()) {
    std::size_t end = all.find('\0', pos);
    if (end == std::string::npos) end = all.size();
    std::string arg = all.substr(pos, end - pos);
    if (arg.rfind(prefix, 0) == 0)
      return parse_u32(arg.c_str() + prefix.size(), dflt);
    pos = end + 1;
  }
  return dflt;
}

} // namespace pyc_ext
