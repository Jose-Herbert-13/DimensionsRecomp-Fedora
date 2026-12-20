#pragma once

#include <cstdint>
#include <optional>

namespace legodimensions::streaming {

struct StalledRead {
  uint32_t queue;
  uint32_t requested;
  uint32_t head;
  int32_t count;
  int32_t credits;
  uint32_t thread_id;
};

std::optional<StalledRead> CurrentStall();

}  // namespace legodimensions::streaming
