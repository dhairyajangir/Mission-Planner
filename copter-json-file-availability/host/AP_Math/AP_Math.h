#pragma once
#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <new>

#define NEW_NOTHROW new(std::nothrow)
inline bool is_zero(double value) { return std::fabs(value) < FLT_EPSILON; }
