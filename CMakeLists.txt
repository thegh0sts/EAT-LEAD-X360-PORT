# eatlead - ReXGlue Recompiled Project
#
# SDK boilerplate lives in generated/rexglue.cmake.

cmake_minimum_required(VERSION 3.25)
# The release number, shown in the log's first line (version_log.cpp).
project(eatlead VERSION 0.2.0 LANGUAGES CXX)
set(EATLEAD_RELEASE "0.2.1")

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(generated/rexglue.cmake)

# Sources
set(EATLEAD_SOURCES
    src/main.cpp
    src/gpu_preload.cpp
    src/crash_win.cpp
    src/version_log.cpp
    src/frame_pacing.cpp
    src/fps_unlock.cpp
    src/achievement_list.cpp
    src/menu_trace.cpp
    src/menu_quit.cpp
    src/pad_prompts.cpp
    src/vibration.cpp
    src/fov.cpp
    src/audio_options.cpp
)

if(WIN32)
    add_executable(eatlead WIN32 ${EATLEAD_SOURCES})
else()
    add_executable(eatlead ${EATLEAD_SOURCES})
endif()

# The FidelityFX DLL is optional with SDK patch 0018 (see below): then the SDK doesn't copy it beside eatlead.exe.
file(STRINGS "${rexglue_DIR}/rexglue_helpers.cmake" EATLEAD_FFX_OPTIONAL REGEX "REXGLUE_COPY_FIDELITYFX")
if(EATLEAD_FFX_OPTIONAL)
    set(REXGLUE_COPY_FIDELITYFX OFF)
endif()

# No Xenos plugin: the game uses the native renderer only, and the SDK is built without it (tools\sdk-patches\0016).
rexglue_setup_target(eatlead)
target_compile_definitions(eatlead PRIVATE EATLEAD_VERSION="${EATLEAD_RELEASE}")

# Skullburglar's native renderer plugin (--gpu_plugin=native, the default), when the SDK was built
# with it (Bourne's tools/build_native.bat). Checked when the build runs, so building the plugin
# later needs no reconfigure.
get_filename_component(EATLEAD_SDK_BIN "${rexglue_DIR}/../../../bin" ABSOLUTE)
file(WRITE ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    "if(EXISTS \"\${SRC}\")\n  file(COPY \"\${SRC}\" DESTINATION \"\${DST}\")\nendif()\n")
# The plugin's file: rexgpu-native[rd].dll in the SDK's bin\ on Windows, librexgpu-native[rd].so in its lib/ on Linux.
if(WIN32)
    set(EATLEAD_NATIVE_PLUGIN "${EATLEAD_SDK_BIN}/rexgpu-native$<$<CONFIG:RelWithDebInfo>:rd>$<$<CONFIG:Debug>:d>.dll")
else()
    get_filename_component(EATLEAD_SDK_LIB "${rexglue_DIR}/../.." ABSOLUTE)
    set(EATLEAD_NATIVE_PLUGIN "${EATLEAD_SDK_LIB}/librexgpu-native$<$<CONFIG:RelWithDebInfo>:rd>$<$<CONFIG:Debug>:d>.so")
endif()
add_custom_command(TARGET eatlead POST_BUILD
    COMMAND ${CMAKE_COMMAND}
        "-DSRC=${EATLEAD_NATIVE_PLUGIN}"
        "-DDST=$<TARGET_FILE_DIR:eatlead>"
        -P ${CMAKE_BINARY_DIR}/copy_if_exists.cmake
    VERBATIM)

# Linux: the game finds its shared libraries next to itself (the SDK sets the RPATH to $ORIGIN), but the SDK's setup
# only copies them there on Windows and macOS. Copy the runtime (and Tracy, when the SDK has it as a shared library)
# next to eatlead, as on Windows (from the Bourne port).
if(UNIX AND NOT APPLE)
    foreach(_eatlead_lib rex::runtime rexruntime rex::TracyClient TracyClient)
        if(TARGET ${_eatlead_lib})
            add_custom_command(TARGET eatlead POST_BUILD
                COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:${_eatlead_lib}> $<TARGET_FILE_DIR:eatlead>
                VERBATIM)
        endif()
    endforeach()
endif()

# AMD FidelityFX runtime DLL (amd_fidelityfx_dx12*.dll, 5 MB). With SDK patch 0018 the runtime delay-loads it and
# only present_effect=fsr2/fsr3 (not offered by the launcher) would use it, falling back to fsr without it; fsr and
# cas are the SDK's own shaders. So it's left out of the game folder, and copies left there by earlier builds are
# removed, with the old Xenos plugin (found in the Bourne port). An older SDK imports it at start-up: then it's
# still copied.
if(WIN32 AND EATLEAD_FFX_OPTIONAL)
    add_custom_command(TARGET eatlead POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E rm -f
            $<TARGET_FILE_DIR:eatlead>/amd_fidelityfx_dx12.dll
            $<TARGET_FILE_DIR:eatlead>/amd_fidelityfx_dx12drel.dll
            $<TARGET_FILE_DIR:eatlead>/rexgpu-xenos.dll
            $<TARGET_FILE_DIR:eatlead>/rexgpu-xenosrd.dll
        COMMENT "Removing unused DLLs from earlier builds")
elseif(WIN32)
    file(GLOB EATLEAD_FFX_DLLS "${EATLEAD_SDK_BIN}/amd_fidelityfx_dx12*.dll")
    if(EATLEAD_FFX_DLLS)
        add_custom_command(TARGET eatlead POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different ${EATLEAD_FFX_DLLS} $<TARGET_FILE_DIR:eatlead>
            COMMENT "Copying FidelityFX runtime")
    endif()
endif()

# The native renderer's images, beside eatlead.exe (it looks in the working folder, which the launcher sets to the
# exe's): the main menu's Quit hint (hints/, patch 0013) and the PlayStation buttons (prompts/, patch 0014).
foreach(_assets hints prompts)
    if(EXISTS "${CMAKE_SOURCE_DIR}/assets/${_assets}")
        add_custom_command(TARGET eatlead POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_directory "${CMAKE_SOURCE_DIR}/assets/${_assets}" "$<TARGET_FILE_DIR:eatlead>/${_assets}")
    endif()
endforeach()
