// Completion queues used by the TU23 archive streaming code.

#include "streaming_completion.h"

#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/kernel/xboxkrnl/rtl.h>
#include <rex/logging.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xsemaphore.h>
#include <rex/system/xthread.h>
#include <rex/thread.h>
#include <rex/types.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <unordered_map>

REXCVAR_DEFINE_BOOL(trace_streaming_completions, false, "Runtime",
                    "Trace TT Games streaming completion publication and consumption")
    .lifecycle(rex::cvar::Lifecycle::kHotReload);

// These are the guest lock routines; the queue is also accessed by unhooked
// guest code, so a host-only mutex would not protect it.
namespace rex::kernel::xboxkrnl {
void RtlEnterCriticalSection_entry(ppc_ptr_t<X_RTL_CRITICAL_SECTION>);
void RtlLeaveCriticalSection_entry(ppc_ptr_t<X_RTL_CRITICAL_SECTION>);
}

extern "C" REX_FUNC(__imp__sub_82ABEAA0);
extern "C" REX_FUNC(__imp__sub_82ABE6B0);

namespace {

using namespace std::chrono_literals;
using rex::X_STATUS;
using rex::kernel::xboxkrnl::X_RTL_CRITICAL_SECTION;
using rex::system::XSemaphore;
using rex::system::XThread;

constexpr int32_t kCapacity = 32;
constexpr uint32_t kRequestQueueOffset = 308;
constexpr uint32_t kClaimRequest = 0x82ABEB00;
constexpr uint32_t kDecodeReservedBuffer = 0x82ABEB8C;
constexpr uint32_t kBlockingArchiveRead = 0x82AC320C;
constexpr uint32_t kAnyCompletion = UINT32_MAX;
constexpr auto kDiagnosticDelay = 3s;

struct CompletionQueue {
  rex::be<uint32_t> entries[kCapacity];
  rex::be<int32_t> size;
  rex::be<uint32_t> semaphore;
  rex::be<int32_t> credits;
  // The guest critical section immediately follows credits, at +140.
};
static_assert(sizeof(CompletionQueue) == 140);

class QueueLock {
 public:
  QueueLock(uint8_t* base, uint32_t queue)
      : section_(reinterpret_cast<X_RTL_CRITICAL_SECTION*>(base + queue +
                                                            sizeof(CompletionQueue)),
                 queue + sizeof(CompletionQueue)) {
    rex::kernel::xboxkrnl::RtlEnterCriticalSection_entry(section_);
  }

  ~QueueLock() { rex::kernel::xboxkrnl::RtlLeaveCriticalSection_entry(section_); }

  QueueLock(const QueueLock&) = delete;
  QueueLock& operator=(const QueueLock&) = delete;

 private:
  ppc_ptr_t<X_RTL_CRITICAL_SECTION> section_;
};

uint32_t ItemId(const uint8_t* base, uint32_t item) {
  return *reinterpret_cast<const rex::be<uint32_t>*>(base + item);
}

bool ReleaseCredit(CompletionQueue& queue, XSemaphore& semaphore) {
  if (!semaphore.ReleaseSemaphore(1, nullptr)) {
    return false;
  }
  queue.credits = int32_t(queue.credits) + 1;
  return true;
}

// One decoder can claim work and then lose the last output buffer to a later
// decoder. If all output buffers then hold newer IDs, the reader cannot return
// any of them until the earlier ID completes. Keep dequeue and reservation in
// request order, while allowing decodes to proceed concurrently after that.
std::mutex g_reservation_table_lock;
std::unordered_map<uint32_t, std::weak_ptr<std::mutex>> g_reservation_table;

std::shared_ptr<std::mutex> ReservationGate(uint32_t queue) {
  std::lock_guard lock(g_reservation_table_lock);
  if (auto existing = g_reservation_table[queue].lock()) {
    return existing;
  }
  std::erase_if(g_reservation_table, [](const auto& entry) {
    return entry.second.expired();
  });
  auto gate = std::make_shared<std::mutex>();
  g_reservation_table[queue] = gate;
  return gate;
}

struct WorkerReservation;
thread_local WorkerReservation* g_worker = nullptr;

struct WorkerReservation {
  explicit WorkerReservation(uint32_t address)
      : queue(address), gate(ReservationGate(queue)), claim(*gate, std::defer_lock),
        previous(g_worker) {
    g_worker = this;
  }

  ~WorkerReservation() { g_worker = previous; }

  void Release() {
    if (claim.owns_lock()) {
      claim.unlock();
    }
  }

  uint32_t queue;
  std::shared_ptr<std::mutex> gate;
  std::unique_lock<std::mutex> claim;
  WorkerReservation* previous;
  uint32_t id = kAnyCompletion;
};

std::mutex g_stall_lock;
std::unordered_map<uint32_t, legodimensions::streaming::StalledRead> g_stalls;

class StallReport {
 public:
  ~StallReport() {
    if (thread_id_) {
      std::lock_guard lock(g_stall_lock);
      g_stalls.erase(thread_id_);
    }
  }

  void Publish(legodimensions::streaming::StalledRead stall) {
    std::lock_guard lock(g_stall_lock);
    thread_id_ = stall.thread_id;
    g_stalls.insert_or_assign(thread_id_, stall);
  }

 private:
  uint32_t thread_id_ = 0;
};

std::atomic<uint64_t> g_trace_sequence{0};

void TraceResult(uint64_t sequence, const char* action, uint32_t queue, uint32_t id,
                 uint32_t item, int32_t count, uint64_t caller) {
  if (sequence) {
    REXLOG_INFO("Streaming completion {} {} queue={:#x} id={:#x} item={:#x} count={} "
                "lr={:#x} guest_tid={:#x}",
                sequence, action, queue, id, item, count, caller, XThread::GetCurrentThreadId());
  }
}

}  // namespace

std::optional<legodimensions::streaming::StalledRead>
legodimensions::streaming::CurrentStall() {
  std::lock_guard lock(g_stall_lock);
  if (g_stalls.empty()) {
    return std::nullopt;
  }
  return g_stalls.begin()->second;
}

REX_HOOK_RAW(sub_82ABEAA0) {
  WorkerReservation worker(ctx.r3.u32 + kRequestQueueOffset);
  __imp__sub_82ABEAA0(ctx, base);
}

REX_HOOK_RAW(sub_82ABE6B0) {
  if (g_worker && ctx.lr == kDecodeReservedBuffer && g_worker->claim.owns_lock()) {
    if (REXCVAR_GET(trace_streaming_completions)) {
      REXLOG_INFO("Streaming buffer reserved: queue={:#x} id={:#x} guest_tid={:#x}",
                  g_worker->queue, g_worker->id, XThread::GetCurrentThreadId());
    }
    g_worker->Release();
  }
  __imp__sub_82ABE6B0(ctx, base);
}

REX_HOOK_RAW(sub_82AB9480) {
  const uint32_t address = ctx.r3.u32;
  const uint32_t item = ctx.r4.u32;
  const auto caller = ctx.lr;
  auto& queue = *reinterpret_cast<CompletionQueue*>(base + address);
  auto semaphore = rex::system::kernel_state()->object_table()->LookupObject<XSemaphore>(
      queue.semaphore);
  if (!semaphore) {
    REXLOG_ERROR("Streaming completion: invalid semaphore for queue {:#x}, lr={:#x}",
                 address, caller);
    return;
  }
  // A null item is the engine's wake-up notification without a payload.
  const uint32_t id = item ? ItemId(base, item) : kAnyCompletion;
  const bool trace = REXCVAR_GET(trace_streaming_completions);
  uint64_t sequence = 0;
  int32_t count = 0;
  {
    QueueLock lock(base, address);
    count = queue.size;
    if (count < 0 || count > kCapacity || (item && count == kCapacity)) {
      REXLOG_ERROR("Streaming completion: invalid queue size {} for {:#x} publishing id={:#x}",
                   count, address, id);
      return;
    }

    // Keep the wake-up and the queue mutation in the same guest critical
    // section. A consumer can claim the token but must then acquire this lock.
    if (!ReleaseCredit(queue, *semaphore)) {
      REXLOG_ERROR("Streaming completion: semaphore full for queue {:#x} publishing id={:#x} "
                   "count={}",
                   address, id, count);
      return;
    }
    if (item) {
      auto* end = queue.entries + count;
      auto* position = std::lower_bound(
          queue.entries, end, static_cast<int32_t>(id), [&](auto entry, int32_t key) {
            return static_cast<int32_t>(ItemId(base, entry)) < key;
          });
      std::memmove(position + 1, position, (end - position) * sizeof(*position));
      *position = item;
      queue.size = ++count;
    }
    if (trace) {
      sequence = ++g_trace_sequence;
    }
  }
  TraceResult(sequence, "publish", address, id, item, count, caller);
}

REX_HOOK_RAW(sub_82AB96A8) {
  const uint32_t address = ctx.r3.u32;
  const uint32_t wanted = ctx.r4.u32;
  const bool blocking = ctx.r5.u8 != 0;
  const auto caller = ctx.lr;
  auto& queue = *reinterpret_cast<CompletionQueue*>(base + address);
  auto semaphore = rex::system::kernel_state()->object_table()->LookupObject<XSemaphore>(
      queue.semaphore);
  ctx.r3.u64 = 0;
  if (!semaphore) {
    REXLOG_ERROR("Streaming completion: invalid semaphore for queue {:#x}, lr={:#x}",
                 address, caller);
    return;
  }

  auto* worker = caller == kClaimRequest && g_worker && g_worker->queue == address
                     ? g_worker
                     : nullptr;
  if (worker) {
    worker->claim.lock();
  }

  const bool trace = REXCVAR_GET(trace_streaming_completions);
  const auto started = std::chrono::steady_clock::now();
  bool reported = false;
  StallReport report;
  for (;;) {
    // Blocking guest calls still wait indefinitely. A finite slice lets the
    // diagnostic also report a queue which never gets any semaphore tokens.
    uint64_t timeout = blocking ? static_cast<uint64_t>(-10'000'000LL) : 0;
    const auto status = semaphore->Wait(0, 0, 0, &timeout);
    uint32_t item = 0;
    uint32_t head = kAnyCompletion;
    uint64_t sequence = 0;
    int32_t count = 0;
    int32_t credits = 0;
    bool retry = status == X_STATUS_TIMEOUT && blocking;
    if (status == X_STATUS_SUCCESS) {
      QueueLock lock(base, address);
      count = queue.size;
      queue.credits = std::max(0, int32_t(queue.credits) - 1);
      if (count > 0 && count <= kCapacity) {
        head = ItemId(base, queue.entries[0]);
        auto* end = queue.entries + count;
        auto* position = wanted == kAnyCompletion
                             ? queue.entries
                             : std::find_if(queue.entries, end, [&](auto entry) {
                                 return ItemId(base, entry) == wanted;
                               });
        if (position != end) {
          // A targeted reader owns only its matching completion. Preserve
          // the order of all other items, including any older completion.
          item = *position;
          std::memmove(position, position + 1, (end - position - 1) * sizeof(*position));
          queue.entries[--count] = 0;
          queue.size = count;
        } else {
          // Put the token back for the consumer that owns these entries.
          if (!ReleaseCredit(queue, *semaphore)) {
            REXLOG_ERROR("Streaming completion: failed to restore token for queue {:#x}", address);
          }
          retry = blocking;
        }
      }
      credits = queue.credits;
      if (trace && (item || !count)) {
        sequence = ++g_trace_sequence;
      }
    }
    if (!retry) {
      ctx.r3.u64 = item;
      if (worker) {
        if (item) {
          worker->id = ItemId(base, item);
        } else {
          worker->Release();
        }
      }
      TraceResult(sequence, "consume", address, item ? ItemId(base, item) : wanted,
                  item, count, caller);
      return;
    }
    if (wanted != kAnyCompletion && !reported &&
        std::chrono::steady_clock::now() - started >= kDiagnosticDelay) {
      const auto thread_id = XThread::GetCurrentThreadId();
      if (caller == kBlockingArchiveRead) {
        report.Publish({address, wanted, head, count, credits, thread_id});
      }
      REXLOG_WARN("Streaming completion stalled: queue={:#x} id={:#x} head={:#x} "
                  "count={} credits={} status={:#x} lr={:#x} guest_tid={:#x}",
                  address, wanted, head, count, credits, status, caller, thread_id);
      reported = true;
    }
    if (status == X_STATUS_SUCCESS) {
      rex::thread::Sleep(1ms);
    }
  }
}
