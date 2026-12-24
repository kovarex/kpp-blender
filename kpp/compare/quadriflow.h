/* std::shuffle and std::priority_queue as kpp's library writes them (stdlib/random/Random.kpp, stdlib/core/
 * PriorityQueue.kpp), for the C++ QuadriFlow that kpp/compare.sh compares with: the numbers that a shuffle draws, and
 * which of several equal elements a queue gives first, are each library's own choice, and QuadriFlow's meshes depend on
 * both. Included before each of its sources (kpp/compare/reference.sh). */
#include <algorithm>
#include <cstdint>
#include <queue>
#include <random>
#include <utility>
#include <vector>

namespace std {

template<typename Engine> uint64_t kpp_up_to(Engine &engine, const uint64_t top)
{
  const uint64_t low = engine.min();
  const uint64_t buckets = top + 1;
  const uint64_t scaling = (engine.max() - low) / buckets;
  uint64_t raw = engine() - low;
  while (raw >= buckets * scaling) {
    raw = engine() - low;
  }
  return raw / scaling;
}

template<typename It, typename Engine> void kpp_shuffle(It first, It last, Engine &&engine)
{
  for (auto i = last - first - 1; i > 0; i--) {
    std::swap(first[i], first[int64_t(kpp_up_to(engine, uint64_t(i)))]);
  }
}

template<typename T> struct kpp_priority_queue {
  std::vector<T> heap;

  bool empty() const
  {
    return heap.empty();
  }
  size_t size() const
  {
    return heap.size();
  }
  const T &top() const
  {
    return heap[0];
  }
  void push(const T &value)
  {
    heap.push_back(value);
    for (size_t i = heap.size() - 1; i > 0;) {
      const size_t parent = (i - 1) / 2;
      if (!(heap[parent] < heap[i])) {
        break;
      }
      std::swap(heap[parent], heap[i]);
      i = parent;
    }
  }
  void pop()
  {
    if (heap.size() > 1) {
      std::swap(heap[0], heap.back());
    }
    heap.pop_back();
    for (size_t i = 0;;) {
      size_t largest = i;
      for (const size_t child : {2 * i + 1, 2 * i + 2}) {
        if (child < heap.size() && heap[largest] < heap[child]) {
          largest = child;
        }
      }
      if (largest == i) {
        break;
      }
      std::swap(heap[i], heap[largest]);
      i = largest;
    }
  }
};

}  // namespace std

#define shuffle kpp_shuffle
#define priority_queue kpp_priority_queue
