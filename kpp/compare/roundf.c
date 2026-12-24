/* roundf that rounds a half to the even number, as _mm_round_ps does: the prebuilt OpenImageIO is compiled for SSE2,
 * whose simd::round calls C's roundf, away from zero; the pipeline's for SSE4.1. Preloaded for the C++ Blender's
 * pictures. */
#include <smmintrin.h>
float roundf(float x)
{
  return _mm_cvtss_f32(
      _mm_round_ss(_mm_setzero_ps(), _mm_set_ss(x), _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC));
}
