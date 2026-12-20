#include "achievement_save.h"

#include <charconv>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>

#ifdef _WIN32
#include <windows.h>
#else
#include <cerrno>
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

#include <nlohmann/json.hpp>
#include <rex/logging.h>
#include <rex/system/achievement_manager.h>
#include <toml++/toml.hpp>

namespace legodimensions::achievements {
namespace {

using rex::system::AchievementEvent;
using rex::system::AchievementManager;
using Json = nlohmann::json;

constexpr int kSaveVersion = 1;
constexpr uint64_t kUnixEpochFileTime = 116'444'736'000'000'000;
constexpr uint64_t kTicksPerSecond = 10'000'000;
constexpr uint64_t kYear10000FileTime = 2'650'467'744'000'000'000;

class SaveLock {
 public:
  explicit SaveLock(const std::filesystem::path& json_path) {
    std::filesystem::create_directories(json_path.parent_path());
    auto path = json_path;
    path += ".lock";
#ifdef _WIN32
    handle_ = CreateFileW(path.c_str(), GENERIC_READ | GENERIC_WRITE,
                          FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_ALWAYS,
                          FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle_ == INVALID_HANDLE_VALUE) {
      throw std::system_error(GetLastError(), std::system_category(), "open achievement lock");
    }
    OVERLAPPED range{};
    if (!LockFileEx(handle_, LOCKFILE_EXCLUSIVE_LOCK, 0, 1, 0, &range)) {
      const auto error = GetLastError();
      CloseHandle(handle_);
      throw std::system_error(error, std::system_category(), "lock achievement save");
    }
#else
    handle_ = open(path.c_str(), O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (handle_ < 0) {
      throw std::system_error(errno, std::generic_category(), "open achievement lock");
    }
    int result;
    do {
      result = flock(handle_, LOCK_EX);
    } while (result < 0 && errno == EINTR);
    if (result < 0) {
      const auto error = errno;
      close(handle_);
      throw std::system_error(error, std::generic_category(), "lock achievement save");
    }
#endif
  }

  ~SaveLock() {
#ifdef _WIN32
    OVERLAPPED range{};
    UnlockFileEx(handle_, 0, 1, 0, &range);
    CloseHandle(handle_);
#else
    close(handle_);
#endif
  }

  SaveLock(const SaveLock&) = delete;
  SaveLock& operator=(const SaveLock&) = delete;

 private:
#ifdef _WIN32
  HANDLE handle_;
#else
  int handle_;
#endif
};

struct Unlock {
  uint64_t filetime;
  std::string name;
  std::string description;
};
using Unlocks = std::map<uint32_t, Unlock>;

std::string UtcTimestamp(uint64_t filetime) {
  using namespace std::chrono;
  const auto unix_seconds = static_cast<int64_t>(filetime / kTicksPerSecond) -
                            static_cast<int64_t>(kUnixEpochFileTime / kTicksPerSecond);
  const sys_seconds instant{seconds{unix_seconds}};
  const auto day = floor<days>(instant);
  const year_month_day date{day};
  const hh_mm_ss time{instant - day};
  char stamp[32];
  std::snprintf(stamp, sizeof(stamp), "%04d-%02u-%02uT%02lld:%02lld:%02lldZ",
                static_cast<int>(date.year()), static_cast<unsigned>(date.month()),
                static_cast<unsigned>(date.day()), static_cast<long long>(time.hours().count()),
                static_cast<long long>(time.minutes().count()),
                static_cast<long long>(time.seconds().count()));
  return stamp;
}

bool ValidFileTime(uint64_t value) {
  return value > 0 && value < kYear10000FileTime;
}

Unlocks ReadUnlocks(const std::filesystem::path& path, uint32_t title_id) {
  if (!std::filesystem::exists(path)) {
    return {};
  }
  std::ifstream file(path, std::ios::binary);
  if (!file) {
    throw std::runtime_error("could not open achievement JSON");
  }
  const auto save = Json::parse(file);
  if (save.at("version") != kSaveVersion || save.at("title_id") != title_id ||
      !save.at("achievements").is_array()) {
    throw std::runtime_error("unsupported achievement JSON format or title ID");
  }
  Unlocks result;
  for (const auto& entry : save.at("achievements")) {
    const auto id = entry.at("id").get<int64_t>();
    const auto ticks = entry.at("filetime").get<std::string>();
    uint64_t filetime = 0;
    const auto [end, error] = std::from_chars(ticks.data(), ticks.data() + ticks.size(), filetime);
    if (!entry.at("id").is_number_integer() || id <= 0 || id > UINT32_MAX ||
        error != std::errc{} || end != ticks.data() + ticks.size() || !ValidFileTime(filetime) ||
        !result.emplace(static_cast<uint32_t>(id),
                        Unlock{filetime, entry.at("name").get<std::string>(),
                               entry.at("description").get<std::string>()}).second) {
      throw std::runtime_error("invalid or duplicate achievement JSON record");
    }
  }
  return result;
}

void WriteAtomically(const std::filesystem::path& path, std::string_view content) {
  auto temporary = path;
  temporary += ".tmp";
  std::ofstream file(temporary, std::ios::binary | std::ios::trunc);
  file << content;
  file.close();
  if (!file) {
    throw std::runtime_error("could not write achievement save");
  }
  std::filesystem::rename(temporary, path);
}

void WriteUnlocks(const std::filesystem::path& path, uint32_t title_id, const Unlocks& unlocks) {
  auto entries = Json::array();
  for (const auto& [id, unlock] : unlocks) {
    entries.push_back({{"id", id}, {"name", unlock.name}, {"description", unlock.description},
                       {"unlocked_at", UtcTimestamp(unlock.filetime)},
                       {"filetime", std::to_string(unlock.filetime)}});
  }
  const Json save = {{"version", kSaveVersion}, {"title_id", title_id},
                     {"achievements", std::move(entries)}};
  WriteAtomically(path, save.dump(2, ' ', false, Json::error_handler_t::replace) + '\n');
}

bool MergeUnlock(Unlocks& unlocks, const AchievementEvent& event) {
  if (!ValidFileTime(event.unlocked_at_filetime)) {
    return false;
  }
  const auto [it, inserted] = unlocks.try_emplace(
      event.achievement.id, Unlock{event.unlocked_at_filetime, event.achievement.label,
                                    event.achievement.description});
  if (!inserted && it->second.filetime > event.unlocked_at_filetime) {
    it->second = {event.unlocked_at_filetime, event.achievement.label, event.achievement.description};
    return true;
  }
  return inserted;
}

void RestoreSdkUnlocks(AchievementManager& manager, const std::filesystem::path& legacy_path,
                       const Unlocks& unlocks) {
  // The pinned SDK can restore exact timestamps through its native TOML loader.
  // Only rebuild that file if JSON has unlocks or earlier timestamps it lacks.
  bool needs_restore = false;
  for (const auto& [id, unlock] : unlocks) {
    const auto sdk_time = manager.GetUnlockTime(id);
    needs_restore |= sdk_time == 0 || sdk_time > unlock.filetime;
  }
  if (!needs_restore) {
    return;
  }

  auto legacy = std::filesystem::exists(legacy_path)
                    ? toml::parse_file(legacy_path.string()) : toml::table{};
  if (const auto* old_ids = legacy["unlocked"].as_array()) {
    toml::table migrated;
    for (const auto& node : *old_ids) {
      const auto id = node.value<int64_t>().value_or(0);
      if (id > 0 && id <= UINT32_MAX) {
        const auto time = manager.GetUnlockTime(static_cast<uint32_t>(id));
        if (ValidFileTime(time)) {
          migrated.insert_or_assign(std::to_string(id),
                                    toml::table{{"filetime", static_cast<int64_t>(time)}});
        }
      }
    }
    legacy.insert_or_assign("unlocked", std::move(migrated));
  }
  if (!legacy["unlocked"].as_table()) {
    legacy.insert_or_assign("unlocked", toml::table{});
  }
  auto& records = *legacy["unlocked"].as_table();
  for (const auto& [id, unlock] : unlocks) {
    const auto key = std::to_string(id);
    const auto previous = records[key]["filetime"].value_or<int64_t>(0);
    if (previous <= 0 || static_cast<uint64_t>(previous) > unlock.filetime) {
      records.insert_or_assign(key, toml::table{{"filetime", static_cast<int64_t>(unlock.filetime)}});
    }
  }

  std::filesystem::create_directories(legacy_path.parent_path());
  std::ostringstream content;
  content << legacy << '\n';
  WriteAtomically(legacy_path, content.str());
  manager.SetUnlockSavePath(legacy_path);
  manager.LoadUnlockState();
}

}  // namespace

void SaveLauncherCatalog(const std::filesystem::path& user_root, const std::string& contents,
                         std::span<const LauncherAchievementImage> images) {
  if (user_root.empty()) {
    return;
  }
  const auto path = user_root / "achievements-catalog.json";
  SaveLock lock(path);
  if (!images.empty()) {
    const auto folder = user_root / "achievement-images";
    std::filesystem::create_directories(folder);
    for (const auto& image : images) {
      const auto png = folder / (std::to_string(image.id) + ".png");
      std::ifstream previous(png, std::ios::binary);
      if (previous) {
        const std::string existing((std::istreambuf_iterator<char>(previous)),
                                   std::istreambuf_iterator<char>());
        previous.close();
        if (existing == image.png) {
          continue;
        }
      }
      WriteAtomically(png, image.png);
    }
  }
  WriteAtomically(path, contents);
}

AchievementSave::AchievementSave(const std::filesystem::path& user_root, uint32_t title_id)
    : json_path_(user_root / "achievements.json"), title_id_(title_id) {
  char name[14];
  std::snprintf(name, sizeof(name), "%08X.toml", static_cast<unsigned>(title_id));
  legacy_path_ = user_root / "achievements" / name;
}

std::shared_ptr<AchievementSave> AchievementSave::Attach(AchievementManager& manager,
                                                        const std::filesystem::path& user_root,
                                                        uint32_t title_id) {
  if (user_root.empty()) {
    return {};
  }
  auto store = std::shared_ptr<AchievementSave>(new AchievementSave(user_root, title_id));
  // This runs after the SDK loads its legacy save and before the guest starts.
  try {
    SaveLock lock(store->json_path_);
    auto unlocks = ReadUnlocks(store->json_path_, title_id);
    bool changed = !std::filesystem::exists(store->json_path_);
    for (const auto& info : manager.ListAchievements()) {
      changed |= MergeUnlock(unlocks, {info, manager.GetUnlockTime(info.id)});
    }
    RestoreSdkUnlocks(manager, store->legacy_path_, unlocks);
    if (changed) {
      WriteUnlocks(store->json_path_, title_id, unlocks);
    }
  } catch (const std::exception& error) {
    REXLOG_WARN("Achievement save initialization failed: {}", error.what());
  }

  manager.RegisterUnlockCallback([weak = std::weak_ptr(store)](const AchievementEvent& event) {
    if (const auto active = weak.lock()) {
      try {
        SaveLock lock(active->json_path_);
        auto unlocks = ReadUnlocks(active->json_path_, active->title_id_);
        if (MergeUnlock(unlocks, event)) {
          WriteUnlocks(active->json_path_, active->title_id_, unlocks);
        }
      } catch (const std::exception& error) {
        REXLOG_WARN("Achievement save update failed: {}", error.what());
      }
    }
  });
  return store;
}

}  // namespace legodimensions::achievements
