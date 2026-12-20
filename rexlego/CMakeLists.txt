# legodimensions - ReXGlue Recompiled Project
#
# SDK boilerplate lives in generated/rexglue.cmake.

cmake_minimum_required(VERSION 3.25)
# Local installations may supply their own Windows icon.
if(WIN32 AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/res/legodimensions.ico")
    project(legodimensions LANGUAGES CXX RC)
    set(LEGODIMENSIONS_RESOURCE res/legodimensions.rc)
else()
    project(legodimensions LANGUAGES CXX)
endif()

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # The pinned SDK provides SDL3 and a Vulkan Xenos plugin on Linux.
    set(REXGLUE_USE_D3D12 OFF)
    set(REXGLUE_USE_VULKAN ON)
endif()

if(NOT EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/generated/rexglue.cmake")
    message(FATAL_ERROR "Run ReXGlue codegen with your Xbox 360 disc and Title Update 23 first. See ../README-dev.md.")
endif()
include(generated/rexglue.cmake)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND NOT REXGLUE_USE_VULKAN)
    message(FATAL_ERROR "The installed ReXGlue SDK must include its Vulkan backend on Linux.")
endif()
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    get_target_property(rexglue_features rex::runtime INTERFACE_COMPILE_DEFINITIONS)
    if(NOT "REX_DIMENSIONS_VULKAN_TUNING=1" IN_LIST rexglue_features)
        message(FATAL_ERROR "Run tools/apply-rexglue-vulkan-patch.sh and rebuild ReXGlue. See ../README-dev.md.")
    endif()
endif()

find_package(nlohmann_json 3.11 QUIET)
if(NOT TARGET nlohmann_json::nlohmann_json)
    include(FetchContent)
    FetchContent_Declare(nlohmann_json
        URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
        URL_HASH SHA256=42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa
        DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
    FetchContent_MakeAvailable(nlohmann_json)
endif()

# Sources
set(LEGODIMENSIONS_SOURCES
    src/main.cpp
    src/achievement_save.cpp
    src/achievement_ui.cpp
    src/discord_presence.cpp
    src/ui_theme.cpp
    src/ui_fonts.cpp
    src/mod_menu.cpp
    src/mod_paths.cpp
    src/main_menu_extras.cpp
    src/skip_cutscenes.cpp
    src/cheat_engine.cpp
    src/cheat_menu.cpp
    src/toypad_app.cpp
    src/updates.cpp
    src/name_trace.cpp
    src/crash_guards.cpp
    src/crash_popup.cpp
)

# Research probes: a guard-page watchpoint on the area flags and the failed
# attempt at forcing the 3D portrait. They are off in a release because one of
# them single-steps every read of a watched page, which is slow enough to look
# like a hang, and neither is any use to a player. Turn them back on with
# -DLEGODIMENSIONS_DEV_PROBES=ON while working on the portrait.
option(LEGODIMENSIONS_DEV_PROBES "Build the area-flag watchpoint and portrait experiments" OFF)
if(LEGODIMENSIONS_DEV_PROBES)
    list(APPEND LEGODIMENSIONS_SOURCES src/icon_probe.cpp src/hub_portrait.cpp
        src/area_watch.cpp)
    add_compile_definitions(LEGODIMENSIONS_DEV_PROBES)
endif()

if(WIN32)
    add_executable(legodimensions WIN32 ${LEGODIMENSIONS_SOURCES} ${LEGODIMENSIONS_RESOURCE})
else()
    add_executable(legodimensions ${LEGODIMENSIONS_SOURCES})
    if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        target_sources(legodimensions PRIVATE src/toypad_overlay.cpp src/toypad_icons.cpp
                               src/streaming_completion.cpp)
    endif()
endif()

rexglue_setup_target(legodimensions GPU_PLUGINS xenos)
target_link_libraries(legodimensions PRIVATE nlohmann_json::nlohmann_json)

if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    find_package(Fontconfig REQUIRED)
    find_package(PNG REQUIRED)
    target_link_libraries(legodimensions PRIVATE Fontconfig::Fontconfig PNG::PNG)
    # ReXGlue sets $ORIGIN on the game, so stage the runtime beside it.
    add_custom_command(TARGET legodimensions POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "$<TARGET_FILE:rex::runtime>" "$<TARGET_FILE_DIR:legodimensions>"
        VERBATIM)
endif()

# An optional local WAV can be staged beside the executable for notifications.
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/res/achievement_unlocked.wav")
    add_custom_command(TARGET legodimensions POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "${CMAKE_CURRENT_SOURCE_DIR}/res/achievement_unlocked.wav"
                "$<TARGET_FILE_DIR:legodimensions>/achievement_unlocked.wav"
        COMMENT "Copying achievement sound next to the executable")
endif()

# The generated translation units (legodimensions_recomp) are where nearly all
# guest CPU time goes, and they were being built for a bare x86-64 without
# AVX2/BMI2/FMA. TheSimpsonsGameRecomp measured this + -O3 as a real win, so
# the shipped builds used x86-64-v3 (Haswell / Zen 1 or newer) up to 0.1.29.
#
# From 0.1.30 the default is x86-64-v2: v3 meant a silent exit at startup on
# every pre-Haswell CPU (issue #15, a Xeon E5-2650 v2), and the game is GPU
# bound, so the AVX2 gain was not worth locking those players out.
#
# It is a cache variable rather than a hard-coded flag because people do build
# this for older CPUs. Passing -DCMAKE_CXX_FLAGS=-march=... does NOT work for
# that: target_compile_options land after CMAKE_CXX_FLAGS on the command line,
# so the value here would win. Lower the floor with:
#
#   cmake -S rexlego -B ... -DLEGODIMENSIONS_X86_BASELINE=x86-64-v2
#
# x86-64-v2 (Nehalem/Bulldozer) is the lowest that builds - the SDK's byte-swap
# helpers need SSSE3. Set it to "none" to supply your own -march in
# CMAKE_CXX_FLAGS. Whatever is chosen here must also be passed to the SDK
# (-DREXGLUE_X86_BASELINE=...), or the two halves disagree about AVX2 and the
# game crashes with an illegal instruction on the CPU that cannot run it.
set(LEGODIMENSIONS_X86_BASELINE "x86-64-v2" CACHE STRING
    "x86 -march baseline for the game and the recompiled code (or \"none\")")

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU"
   AND CMAKE_SYSTEM_PROCESSOR MATCHES "x86_64|AMD64|amd64")
    if(LEGODIMENSIONS_X86_BASELINE AND NOT LEGODIMENSIONS_X86_BASELINE STREQUAL "none")
        message(STATUS "legodimensions x86 baseline: -march=${LEGODIMENSIONS_X86_BASELINE}")
        target_compile_options(legodimensions PRIVATE -march=${LEGODIMENSIONS_X86_BASELINE})
    endif()
    if(TARGET legodimensions_recomp)
        target_compile_options(legodimensions_recomp PRIVATE
            $<$<CONFIG:RelWithDebInfo,Release>:-O3>)
        if(LEGODIMENSIONS_X86_BASELINE AND NOT LEGODIMENSIONS_X86_BASELINE STREQUAL "none")
            target_compile_options(legodimensions_recomp PRIVATE
                -march=${LEGODIMENSIONS_X86_BASELINE})
        endif()
    endif()
endif()
