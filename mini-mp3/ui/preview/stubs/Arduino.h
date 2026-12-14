// Minimal Arduino stand-in so the UI code and Adafruit GFX build on a PC for previews.
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <ctype.h>
#include <stdio.h>
#include <stdarg.h>
#include <string>
#include <vector>
#include <algorithm>
using std::min; using std::max;
#define PROGMEM
#define pgm_read_byte(a) (*(const uint8_t *)(a))
#define pgm_read_word(a) (*(const uint16_t *)(a))
typedef bool boolean;
#define radians(d) ((d) * 0.017453292519943295)
typedef uint8_t byte;
class __FlashStringHelper;
uint32_t millis();
inline void delay(int) {}
class String {
 public:
  std::string s;
  String() {}
  String(const char *c) : s(c ? c : "") {}
  String(const std::string &x) : s(x) {}
  String(int v) : s(std::to_string(v)) {}
  String(unsigned v) : s(std::to_string(v)) {}
  String(long v) : s(std::to_string(v)) {}
  String(unsigned long v) : s(std::to_string(v)) {}
  const char *c_str() const { return s.c_str(); }
  unsigned length() const { return s.size(); }
  char operator[](unsigned i) const { return i < s.size() ? s[i] : 0; }
  int indexOf(char c, unsigned from = 0) const { auto r = s.find(c, from); return r == std::string::npos ? -1 : (int)r; }
  int indexOf(const String &x, unsigned from = 0) const { auto r = s.find(x.s, from); return r == std::string::npos ? -1 : (int)r; }
  int indexOf(const char *x, unsigned from = 0) const { return indexOf(String(x), from); }
  String substring(unsigned a) const { return a < s.size() ? String(s.substr(a)) : String(); }
  String substring(unsigned a, unsigned b) const { return a < s.size() && b > a ? String(s.substr(a, b - a)) : String(); }
  void remove(unsigned i) { if (i < s.size()) s.erase(i); }
  int toInt() const { return atoi(s.c_str()); }
  void toLowerCase() { for (auto &c : s) c = tolower(c); }
  bool startsWith(const char *p) const { return s.rfind(p, 0) == 0; }
  String operator+(const String &o) const { return String(s + o.s); }
  String operator+(const char *o) const { return String(s + o); }
  String &operator+=(const String &o) { s += o.s; return *this; }
  bool operator==(const String &o) const { return s == o.s; }
};
inline String operator+(const char *a, const String &b) { return String(std::string(a) + b.s); }
#include "Print.h"
struct SerialStub { void printf(const char *f, ...) { va_list a; va_start(a, f); vfprintf(stderr, f, a); va_end(a); } void println(const char *s) { fprintf(stderr, "%s\n", s); } };
extern SerialStub Serial;
