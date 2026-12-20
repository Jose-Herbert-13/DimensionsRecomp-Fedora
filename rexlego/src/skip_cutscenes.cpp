// legodimensions - ReXGlue Recompiled Project
//
// Skippable cutscenes without typing N0CUT5 every session.
//
// The code-entry handler (sub_83A0AB68) matches "N0CUT5" and then does exactly
// one thing: sub_83835188(obj, 1), which is `stb r4, 344(r3)`, with obj read
// from the global at 0x848BFFAC. So the whole cheat is one byte, +344 in that
// object, and it is not saved - it lasts until the game is closed.
//
// Hooking the getter (sub_83835180, `lbz r3, 344(r3)`) to return 1 was tried on
// 2026-09-03 and did nothing: the engine reads the byte directly as well, so the
// byte itself has to be set. A small thread does that, the same write the code
// makes, and repeats it in case the object is rebuilt between levels.

#include "skip_cutscenes.h"

#include <atomic>
#include <chrono>
#include <cstring>
#include <thread>

#if defined(__linux__)
#include <bit>
#include <cmath>
#include <rex/hook.h>
#include <rex/system/xthread.h>
#include "streaming_completion.h"
#endif

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xmemory.h>

REXCVAR_DEFINE_BOOL(skip_cutscenes, true, "Gameplay",
                    "Cutscenes can be skipped, as if the N0CUT5 code had been typed")
    .lifecycle(rex::cvar::Lifecycle::kHotReload);

#if defined(__linux__)
REXCVAR_DECLARE(bool, trace_streaming_completions);
REXCVAR_DEFINE_BOOL(cutscene_watchdog, true, "Gameplay",
                    "Recover a cutscene whose timeline stalls while it is waiting for archive I/O")
    .lifecycle(rex::cvar::Lifecycle::kHotReload);

extern "C" REX_FUNC(__imp__sub_8384B868);
extern "C" REX_FUNC(sub_8383B880);
extern "C" REX_FUNC(sub_83838ED8);
extern "C" REX_FUNC(sub_83839B38);
#endif

namespace legodimensions::skip_cutscenes {
namespace {

constexpr uint32_t kCheatObjectGlobal = 0x848BFFAC;
constexpr uint32_t kFlagOffset = 344;

std::atomic<bool> g_running{false};

// A heap lookup only says the address is in some heap's range, not that the
// page behind it exists: reading 0x818200xx that way crashed the first build at
// startup. Ask for the page's protection, as area_watch.cpp does.
template <typename MemoryT>
bool IsCommitted(MemoryT* memory, uint32_t address) {
  auto* heap = memory->LookupHeap(address);
  uint32_t protect = 0;
  return heap && heap->QueryProtect(address, &protect) && protect != 0;
}

uint32_t Load32(const uint8_t* base, uint32_t address) {
  uint32_t v;
  std::memcpy(&v, base + address, sizeof(v));
  return __builtin_bswap32(v);
}

#if defined(__linux__)
// The active BuilderCutObj and current playback instance are reached through
// the same manager links used by the engine's skip input. The playhead was
// verified to advance independently of file reads in a normal CU3 segment.
constexpr uint32_t kBuilderCutObjVtable = 0x8235720C;
constexpr auto kNoProgressLimit = std::chrono::seconds(3);

struct SceneProgress {
  uint32_t scene = 0;
  uint32_t descriptor = 0;
  uint32_t id = 0;
  uint32_t player = 0;
  uint32_t frame = 0;
  float playhead = 0.0f;
  uint8_t flags = 0;

  bool SamePlayback(const SceneProgress& other) const {
    return scene == other.scene && descriptor == other.descriptor && id == other.id &&
           player == other.player;
  }
};

template <typename MemoryT>
bool CanRead(MemoryT* memory, uint32_t address, uint32_t size) {
  if (!address || address > UINT32_MAX - (size - 1)) {
    return false;
  }
  auto* heap = memory->LookupHeap(address);
  return heap && heap->QueryRangeAccess(address, address + size - 1) !=
                     rex::memory::PageAccess::kNoAccess;
}

template <typename MemoryT>
SceneProgress ReadProgress(MemoryT* memory, const uint8_t* base) {
  if (!CanRead(memory, kCheatObjectGlobal, 4)) {
    return {};
  }
  const auto manager = Load32(base, kCheatObjectGlobal);
  if (!CanRead(memory, manager, 200)) {
    return {};
  }
  const auto owner = Load32(base, manager + 196);
  if (!CanRead(memory, owner, 76)) {
    return {};
  }
  const auto scene = Load32(base, owner + 56);
  const auto descriptor = Load32(base, owner + 72);
  if (!CanRead(memory, scene, 121) || !CanRead(memory, descriptor, 529) ||
      Load32(base, scene) != kBuilderCutObjVtable || Load32(base, scene + 104) != owner) {
    return {};
  }
  const auto player = Load32(base, scene + 44);
  if (!CanRead(memory, player, 128)) {
    return {};
  }
  const auto playhead = std::bit_cast<float>(Load32(base, player + 124));
  const auto flags = base[descriptor + 528];
  if (!std::isfinite(playhead) || playhead < 0.0f || !(base[scene + 120] & 0x20) ||
      (flags & 0xCC)) {
    return {};
  }
  return {scene, descriptor, Load32(base, descriptor + 8), player,
          Load32(base, scene + 116), playhead, flags};
}

bool RequestGameSkip(PPCContext& ctx, uint8_t* base, const SceneProgress& scene) {
  // Reuse the engine's forced-skip branch at 83A68A60. The scene lookup
  // traverses the live world; the selected object must still be the one
  // measured above. Guest helper calls use a small separate stack frame.
  auto scratch = ctx;
  const auto sp = scratch.r1.u32;
  constexpr uint32_t kFrameSize = 112;
  scratch.r1.u64 = sp - kFrameSize;
  const auto backchain = __builtin_bswap32(sp);
  std::memcpy(base + scratch.r1.u32, &backchain, sizeof(backchain));
  scratch.r3.u64 = scene.descriptor;
  sub_8383B880(scratch, base);
  if (!scratch.r3.u32) {
    return false;
  }
  scratch.r4.u64 = scene.descriptor;
  sub_83838ED8(scratch, base);
  if (scratch.r3.u32 != scene.scene) {
    return false;
  }
  scratch.r4.u64 = 1;
  sub_83839B38(scratch, base);
  return true;
}

void TickWatchdog(PPCContext& ctx, uint8_t* base) {
  auto* thread = rex::system::XThread::IsInThread() ? rex::system::XThread::GetCurrentThread()
                                                  : nullptr;
  if (!thread || !thread->main_thread()) {
    return;
  }

  using Clock = std::chrono::steady_clock;
  // Only accessed from the main guest thread, after the regular frame update.
  static SceneProgress previous;
  static Clock::time_point last_progress;
  static bool advancing = false;
  static bool recovery_attempted = false;
  auto* ks = rex::system::kernel_state();
  const auto now = Clock::now();
  const auto scene = ks && REXCVAR_GET(cutscene_watchdog)
                         ? ReadProgress(ks->memory(), base)
                         : SceneProgress{};
  if (!scene.scene || !scene.SamePlayback(previous)) {
    previous = scene;
    last_progress = now;
    advancing = false;
    recovery_attempted = false;
    return;
  }
  if (scene.playhead != previous.playhead) {
    if (!advancing && REXCVAR_GET(trace_streaming_completions)) {
      REXLOG_INFO("Cutscene watchdog tracking: scene={:#x} id={:#x} player={:#x} playhead={}",
                  scene.scene, scene.id, scene.player, scene.playhead);
    }
    advancing = true;
    last_progress = now;
    previous = scene;
    return;
  }
  if (!advancing || recovery_attempted || now - last_progress < kNoProgressLimit) {
    return;
  }

  // A scripted hold, Toy Pad prompt or pause can also stop the cursor. Only
  // an active blocked archive read is grounds to end a stalled transition.
  const auto stall = legodimensions::streaming::CurrentStall();
  if (!stall || ctx.r1.u32 < 512) {
    return;
  }
  auto* stack = ks->memory()->LookupHeap(ctx.r1.u32 - 512);
  if (!stack || stack->QueryRangeAccess(ctx.r1.u32 - 512, ctx.r1.u32 - 1) !=
                    rex::memory::PageAccess::kReadWrite) {
    return;
  }
  recovery_attempted = true;
  REXLOG_WARN("Cutscene watchdog: scene={:#x} id={:#x} player={:#x} frame={} playhead={} "
              "flags={:#x} queue={:#x} wanted={:#x} head={:#x} count={} credits={} "
              "reader_tid={:#x} main_lr={:#x} main_sp={:#x}",
              scene.scene, scene.id, scene.player, scene.frame, scene.playhead, scene.flags,
              stall->queue, stall->requested, stall->head, stall->count, stall->credits,
              stall->thread_id, ctx.lr, ctx.r1.u32);
  if (RequestGameSkip(ctx, base, scene)) {
    REXLOG_INFO("Cutscene watchdog: submitted engine skip for scene {:#x}", scene.scene);
  } else {
    REXLOG_WARN("Cutscene watchdog: engine no longer selected scene {:#x}", scene.scene);
  }
}
#endif

void Loop() {
  bool logged = false;
  bool last_wanted = !REXCVAR_GET(skip_cutscenes);
  while (g_running.load()) {
    auto* ks = rex::system::kernel_state();
    auto* memory = ks ? ks->memory() : nullptr;
    if (memory) {
      uint8_t* base = memory->virtual_membase();
      const bool wanted = REXCVAR_GET(skip_cutscenes);
      // Before the title's image is mapped the global itself is not readable.
      const uint32_t object =
          IsCommitted(memory, kCheatObjectGlobal) ? Load32(base, kCheatObjectGlobal) : 0;
      if (object && IsCommitted(memory, object) && IsCommitted(memory, object + kFlagOffset)) {
        uint8_t& flag = base[object + kFlagOffset];
        if (wanted && flag == 0) {
          flag = 1;
          if (!logged) {
            REXLOG_INFO("Skip cutscenes: on (N0CUT5 flag set at {:08X})", object + kFlagOffset);
            logged = true;
          }
        } else if (!wanted && last_wanted && flag != 0) {
          // Only undo it when the setting was just turned off; a code typed by
          // hand with the setting off is left alone.
          flag = 0;
          REXLOG_INFO("Skip cutscenes: off");
        }
      }
      last_wanted = wanted;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
  }
}

}  // namespace

void Start() {
  if (g_running.exchange(true)) {
    return;
  }
  // Detached: the process hard-exits on close, and this only touches guest
  // memory that outlives it for that whole time.
  std::thread(Loop).detach();
}

}  // namespace legodimensions::skip_cutscenes

#if defined(__linux__)
REX_HOOK_RAW(sub_8384B868) {
  // The regular cutscene update advances the same playback cursor and can
  // itself request a skip. Run after it has unwound its update and locks.
  __imp__sub_8384B868(ctx, base);
  legodimensions::skip_cutscenes::TickWatchdog(ctx, base);
}
#endif
