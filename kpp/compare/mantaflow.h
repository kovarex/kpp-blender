/* std::hypot of three numbers as kpp's library computes it (stdlib/clib/CMath.kpp), for the C++ Mantaflow that
 * kpp/compare.sh compares with: in double and rounded to a float once, where libstdc++ computes it in float, whose last
 * digit differs for a part of the values. Every norm of a solver's vectors is one. Included before each of its sources
 * (kpp/compare/reference.sh). */
#include <algorithm>
#include <cmath>
#include <complex>
#include <iostream>
#include <map>
#include <random>
#include <string>
#include <valarray>
#include <vector>

namespace std {

inline double kpp_hypot(double x, double y, double z)
{
  return ::hypot(::hypot(x, y), z);
}
inline float kpp_hypot(float x, float y, float z)
{
  return float(kpp_hypot(double(x), double(y), double(z)));
}

}  // namespace std

#define hypot kpp_hypot
