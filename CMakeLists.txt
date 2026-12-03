cmake_minimum_required(VERSION 3.5...4.0)

project(pvz-portable LANGUAGES C CXX ASM)

option(BUILD_STATIC "Static link for a standalone exe (Windows, non-MSVC)" OFF)
if(BUILD_STATIC)
	if(WIN32 AND NOT MSVC)
		set(CMAKE_FIND_LIBRARY_SUFFIXES ".a")
		set(BUILD_SHARED_LIBS OFF)
		add_link_options(-static)
	elseif(MSVC)
		message(WARNING "BUILD_STATIC is not supported for MSVC. Use a vcpkg -static triplet instead.")
		set(BUILD_STATIC OFF)
	else()
		message(WARNING "BUILD_STATIC is only supported on Windows with MinGW-based toolchains.")
		set(BUILD_STATIC OFF)
	endif()
endif()

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if (CMAKE_GENERATOR MATCHES "Ninja")
	set(CMAKE_CXX_SCAN_FOR_MODULES OFF)
endif()

if(MSVC)
	if(DEFINED VCPKG_TARGET_TRIPLET AND VCPKG_TARGET_TRIPLET MATCHES "-static")
		set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
	elseif(DEFINED VCPKG_TARGET_TRIPLET)
		set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreadedDLL$<$<CONFIG:Debug>:Debug>")
	endif()
endif()

# The game: the CircleShootApp repo, in src/CircleShoot unless it's elsewhere
set(CIRCLESHOOT_DIR "${CMAKE_CURRENT_SOURCE_DIR}/src/CircleShoot" CACHE PATH "The CircleShootApp repo")

file(GLOB SOURCES
	${CIRCLESHOOT_DIR}/source/CircleShoot/*.cpp
	src/SexyAppFramework/*.cpp
	src/SexyAppFramework/graphics/*.cpp
	src/SexyAppFramework/imagelib/*.cpp
	src/SexyAppFramework/misc/*.cpp
	src/SexyAppFramework/paklib/*.cpp
	src/SexyAppFramework/sound/*.cpp
	src/SexyAppFramework/widget/*.cpp
	src/SexyAppFramework/fcaseopen/*.c
	#src/SexyAppFramework/ogg/*.c
	#src/*.cpp
	#src/Sexy.TodLib/*.cpp
	#src/Lawn/*.cpp
	#src/Lawn/Widget/*.cpp
	#src/Lawn/System/*.cpp
)

# these files are included and must not be built in the project
list(REMOVE_ITEM SOURCES
	${CMAKE_CURRENT_SOURCE_DIR}/src/Sexy.TodLib/TodDrawTriangle.cpp
	${CMAKE_CURRENT_SOURCE_DIR}/src/Sexy.TodLib/TodDrawTriangleInc.cpp
)

set(LOW_MEMORY OFF CACHE BOOL "Enable low memory mode")
set(DOWNSCALE_COUNT 1 CACHE STRING "Image downscale count")
if(NINTENDO_SWITCH)
	set(VORBIS_LIB vorbisfile vorbis)
	list(APPEND SOURCES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/switch/Window.cpp
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/switch/Input.cpp
	)
	list(APPEND PLAT_INCLUDES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/switch
	)
elseif(NINTENDO_3DS)
	set(LOW_MEMORY ON)
	set(DOWNSCALE_COUNT 2)
	ctr_add_shader_library(colored ${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds/graphics/colored.v.pica)
	ctr_add_shader_library(textured ${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds/graphics/textured.v.pica)
	dkp_add_embedded_binary_library(shaders colored textured)
	list(APPEND SOURCES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds/graphics/Window.cpp
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds/graphics/GLInterface.cpp
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds/Input.cpp
	)
	list(APPEND PLAT_INCLUDES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/3ds
	)
elseif(EMSCRIPTEN)
	# libopenmpt (the game's music is a .mo3 module) has no Emscripten port: it's downloaded and built here, once,
	# since SDL Mixer X looks for it when configuring.
	set(OPENMPT_VERSION 0.8.4)
	set(OPENMPT_PREFIX "${CMAKE_BINARY_DIR}/openmpt")
	if(NOT EXISTS "${OPENMPT_PREFIX}/lib/libopenmpt.a")
		set(OPENMPT_SRC "${CMAKE_BINARY_DIR}/openmpt-src")
		message(STATUS "Building libopenmpt ${OPENMPT_VERSION}")
		file(DOWNLOAD "https://lib.openmpt.org/files/libopenmpt/src/libopenmpt-${OPENMPT_VERSION}+release.makefile.tar.gz"
			"${CMAKE_BINARY_DIR}/libopenmpt.tar.gz"
			EXPECTED_HASH SHA256=9f610ac26b2656f8edef85ffdac95b6495037108ec6d937fe913c5fe4751c44e)
		file(REMOVE_RECURSE "${OPENMPT_SRC}")
		file(ARCHIVE_EXTRACT INPUT "${CMAKE_BINARY_DIR}/libopenmpt.tar.gz" DESTINATION "${OPENMPT_SRC}")
		file(GLOB OPENMPT_SRC_DIR "${OPENMPT_SRC}/libopenmpt-*")
		include(ProcessorCount)
		ProcessorCount(OPENMPT_JOBS)
		set(OPENMPT_MAKE emmake make CONFIG=emscripten STATIC_LIB=1 SHARED_LIB=0 EXAMPLES=0 OPENMPT123=0 TEST=0
			NO_ZLIB=1 NO_MPG123=1 NO_OGG=1 NO_VORBIS=1 NO_VORBISFILE=1 NO_PORTAUDIO=1 NO_PORTAUDIOCPP=1
			NO_PULSEAUDIO=1 NO_SDL2=1 NO_FLAC=1 NO_SNDFILE=1 "PREFIX=${OPENMPT_PREFIX}")
		execute_process(COMMAND ${OPENMPT_MAKE} -j${OPENMPT_JOBS} WORKING_DIRECTORY "${OPENMPT_SRC_DIR}"
			RESULT_VARIABLE OPENMPT_RESULT OUTPUT_QUIET)
		if(OPENMPT_RESULT EQUAL 0)
			execute_process(COMMAND ${OPENMPT_MAKE} install WORKING_DIRECTORY "${OPENMPT_SRC_DIR}"
				RESULT_VARIABLE OPENMPT_RESULT OUTPUT_QUIET)
		endif()
		if(NOT OPENMPT_RESULT EQUAL 0)
			message(FATAL_ERROR "Building libopenmpt failed")
		endif()
	endif()
	list(APPEND CMAKE_FIND_ROOT_PATH "${OPENMPT_PREFIX}")
	# Emscripten builds its ports the first time they're linked, but SDL Mixer X looks for the libraries now. And
	# its Vorbis port has vorbisfile inside libvorbis.
	execute_process(COMMAND "${EMSCRIPTEN_ROOT_PATH}/embuilder" build ogg vorbis mpg123 RESULT_VARIABLE PORTS_RESULT)
	if(NOT PORTS_RESULT EQUAL 0)
		message(FATAL_ERROR "Building Emscripten's ogg, vorbis and mpg123 ports failed")
	endif()
	set(VorbisFile_LIBRARY "${EMSCRIPTEN_SYSROOT}/lib/wasm32-emscripten/libvorbis.a" CACHE FILEPATH "" FORCE)
	find_library(OPENMPT_LIBRARY NAMES openmpt libopenmpt REQUIRED)
	set(OPENMPT_LIB ${OPENMPT_LIBRARY})

	list(APPEND SOURCES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/emscripten/Window.cpp
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/default/Input.cpp
	)
	list(APPEND PLAT_INCLUDES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/emscripten
	)
else()
	if(VCPKG_TOOLCHAIN)
		find_package(Vorbis CONFIG REQUIRED)
		find_package(Ogg CONFIG REQUIRED)
		find_package(libopenmpt CONFIG REQUIRED)
		find_package(mpg123 CONFIG REQUIRED)
		set(VORBIS_LIB Vorbis::vorbis Vorbis::vorbisfile)
		set(OGG_LIB Ogg::ogg)
		set(OPENMPT_LIB libopenmpt::libopenmpt)
		set(MPG123_LIB MPG123::libmpg123)
	else()
		find_library(OGG_LIBRARY NAMES ogg libogg REQUIRED)
		find_library(VORBIS_LIBRARY NAMES vorbis libvorbis REQUIRED)
		find_library(VORBISFILE_LIBRARY NAMES vorbisfile libvorbisfile REQUIRED)
		find_library(OPENMPT_LIBRARY NAMES openmpt libopenmpt REQUIRED)
		find_library(MPG123_LIBRARY NAMES mpg123 libmpg123 REQUIRED)

		set(VORBIS_LIB ${VORBISFILE_LIBRARY} ${VORBIS_LIBRARY})
		set(OGG_LIB ${OGG_LIBRARY})
		set(OPENMPT_LIB ${OPENMPT_LIBRARY})
		set(MPG123_LIB ${MPG123_LIBRARY})
	endif()
	list(APPEND SOURCES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/default/Window.cpp
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/default/Input.cpp
	)
	list(APPEND PLAT_INCLUDES
		${CMAKE_CURRENT_SOURCE_DIR}/src/SexyAppFramework/platform/default
	)
endif()

if(CMAKE_BUILD_TYPE AND CMAKE_BUILD_TYPE MATCHES "^[Dd][Ee][Bb][Uu][Gg]$")
	set(WIN_CONSOLE_DEFAULT ON)
	set(PVZ_DEBUG_DEFAULT ON)
else()
	set(WIN_CONSOLE_DEFAULT OFF)
	set(PVZ_DEBUG_DEFAULT OFF)
endif()

option(PVZ_DEBUG "Enable _PVZ_DEBUG macro to enable cheats, hidden features, etc." ${PVZ_DEBUG_DEFAULT})
option(LIMBO_PAGE "Enable limbo page to access hidden levels" ON)
option(CONSOLE "Show console on Windows" ${WIN_CONSOLE_DEFAULT})
option(DO_FIX_BUGS "Define DO_FIX_BUGS macro (Community fixes for original game bugs of 1.2.0.1073 GOTY Edition)" OFF)

if(EMSCRIPTEN)
	list(PREPEND CMAKE_MODULE_PATH "${PROJECT_SOURCE_DIR}/CMake")
	set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -sUSE_SDL=2 -sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sUSE_LIBJPEG=1 -sUSE_OGG=1 -sUSE_VORBIS=1 -sUSE_MPG123=1")
	set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -sUSE_SDL=2 -sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sUSE_LIBJPEG=1 -sUSE_OGG=1 -sUSE_VORBIS=1 -sUSE_MPG123=1")
else()
	find_package(Threads REQUIRED)
	find_package(ZLIB REQUIRED)
	find_package(JPEG REQUIRED)
	find_package(PNG REQUIRED)
	find_package(SDL2 REQUIRED)
endif()

function(_pvz_patch_sdl2_iface_libs target)
	get_target_property(_libs ${target} INTERFACE_LINK_LIBRARIES)
	if(NOT _libs)
		return()
	endif()
	set(_patched)
	foreach(_lib IN LISTS _libs)
		if(_lib STREQUAL "SDL2::SDL2")
			list(APPEND _patched SDL2::SDL2-static)
		else()
			list(APPEND _patched "${_lib}")
		endif()
	endforeach()
	set_target_properties(${target} PROPERTIES INTERFACE_LINK_LIBRARIES "${_patched}")
endfunction()

if(BUILD_STATIC AND TARGET SDL2::SDL2-static)
	if(TARGET SDL2::SDL2main)
		_pvz_patch_sdl2_iface_libs(SDL2::SDL2main)
	endif()
	set(SDL2_LINK_TARGET SDL2::SDL2-static)
else()
	set(SDL2_LINK_TARGET SDL2::SDL2)
endif()

set(USE_OGG_VORBIS_STB OFF)
set(SDL_MIXER_X_STATIC ON CACHE BOOL "Build static library of SDL Mixer X")
set(SDL_MIXER_X_SHARED OFF CACHE BOOL "Build shared library of SDL Mixer X")
set(USE_MIDI OFF CACHE BOOL "SDL Mixer X midi")
set(USE_MODPLUG OFF CACHE BOOL "SDL Mixer X modplug")
set(USE_XMP OFF CACHE BOOL "SDL Mixer X xmp")
set(USE_OPUS OFF CACHE BOOL "SDL Mixer X opus")
set(USE_DRFLAC OFF CACHE BOOL "SDL Mixer X flac")
set(USE_PXTONE OFF CACHE BOOL "SDL Mixer X pxtone")
add_subdirectory(src/SexyAppFramework/sound/SDL-Mixer-X)

# Patch SDL-Mixer-X's transitive SDL2 dep without touching vendored CMake files
if(BUILD_STATIC AND TARGET SDL2::SDL2-static)
	_pvz_patch_sdl2_iface_libs(SDL2_mixer_ext_Static)
endif()

# The game includes the framework's headers without their folders ("SexyAppFramework/Graphics.h"): a flat folder of
# links to them, which scripts/create_flat_directory.sh makes in src/. The web build makes its own in the build folder.
set(SEXYAPP_FLAT_DIR "${PROJECT_SOURCE_DIR}/src/SexyAppFrameworkFlat")
if(EMSCRIPTEN)
	set(SEXYAPP_FLAT_DIR "${CMAKE_BINARY_DIR}/SexyAppFrameworkFlat")
	file(REMOVE_RECURSE "${SEXYAPP_FLAT_DIR}")
	file(MAKE_DIRECTORY "${SEXYAPP_FLAT_DIR}/SexyAppFramework")
	file(GLOB_RECURSE SEXYAPP_FILES "${PROJECT_SOURCE_DIR}/src/SexyAppFramework/*")
	foreach(SEXYAPP_FILE IN LISTS SEXYAPP_FILES)
		if(NOT SEXYAPP_FILE MATCHES "/platform/|/sound/SDL-Mixer-X/")
			get_filename_component(SEXYAPP_NAME "${SEXYAPP_FILE}" NAME)
			file(CREATE_LINK "${SEXYAPP_FILE}" "${SEXYAPP_FLAT_DIR}/SexyAppFramework/${SEXYAPP_NAME}" SYMBOLIC)
		endif()
	endforeach()
endif()

# Android requires a shared library loaded by SDLActivity; other platforms use an executable.
if(ANDROID)
	add_library(pvz-portable SHARED ${SOURCES})
elseif(IOS)
	add_executable(pvz-portable MACOSX_BUNDLE ${SOURCES})
else()
	add_executable(pvz-portable ${SOURCES})
endif()

target_include_directories(pvz-portable PRIVATE
	${PLAT_INCLUDES}
	${PROJECT_SOURCE_DIR}/src
	${PROJECT_SOURCE_DIR}/src/SexyAppFramework
	${SEXYAPP_FLAT_DIR}
	${PROJECT_SOURCE_DIR}/src/SexyAppFramework/sound/SDL-Mixer-X/include
	${SDL2_INCLUDE_DIRS}
)
target_compile_definitions(pvz-portable PRIVATE
	$<$<BOOL:${PVZ_DEBUG}>:_PVZ_DEBUG>
	$<$<BOOL:${LIMBO_PAGE}>:_PVZ_LIMBO_PAGE>
	$<$<BOOL:${DO_FIX_BUGS}>:DO_FIX_BUGS>
)

# disable zuma debug commands
target_compile_definitions(pvz-portable PRIVATE RELEASEFINAL)

# use directory picker
set_property(TARGET pvz-portable PROPERTY OUTPUT_NAME zuma-portable)
if (APPLE AND NOT IOS)
	set_property(SOURCE 
		${CIRCLESHOOT_DIR}/source/CircleShoot/Main.cpp
		APPEND_STRING PROPERTY COMPILE_FLAGS " -x objective-c++ "
	)
	target_link_libraries(pvz-portable PRIVATE
		"-framework Foundation"
		"-framework AppKit"
	)
	set_target_properties(pvz-portable PROPERTIES
		MACOSX_BUNDLE TRUE
		MACOSX_BUNDLE_GUI_IDENTIFIER "io.itch.ksylvestre.zuma-portable"
		MACOSX_BUNDLE_BUNDLE_NAME "Zuma Portable"
		MACOSX_BUNDLE_BUNDLE_VERSION "0.1"
		MACOSX_BUNDLE_SHORT_VERSION_STRING "0.1"
		MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/zuma/Info.plist.in"
	)
endif()

target_compile_features(pvz-portable PRIVATE cxx_std_20)

if (LOW_MEMORY)
	target_compile_definitions(pvz-portable PRIVATE LOW_MEMORY)
endif()
target_compile_definitions(pvz-portable PRIVATE IMG_DOWNSCALE=${DOWNSCALE_COUNT})

if(EMSCRIPTEN)
	# Web build, for a page that runs the game with callMain (the page comes from the site hosting the game): the
	# game's .js, .wasm and .data, with the game's own data folders (from a copy of Zuma Deluxe: ZUMA_DATA_DIR) at /,
	# where the framework looks for them. Saves go to /libsdl/kyle-sylvestre/ZumaPortable, which the page keeps.
	set(ZUMA_DATA_DIR "" CACHE PATH "Zuma Deluxe's folder (with properties/, images/, levels/...)")
	if(NOT EXISTS "${ZUMA_DATA_DIR}/properties/resources.xml")
		message(FATAL_ERROR "Set ZUMA_DATA_DIR to Zuma Deluxe's folder: ${ZUMA_DATA_DIR}/properties/resources.xml not found")
	endif()
	set(ZUMA_DATA_OPTIONS)
	foreach(ZUMA_FOLDER fonts images levels music properties sounds)
		list(APPEND ZUMA_DATA_OPTIONS "SHELL:--preload-file ${ZUMA_DATA_DIR}/${ZUMA_FOLDER}@/${ZUMA_FOLDER}")
		set_property(TARGET pvz-portable APPEND PROPERTY LINK_DEPENDS "${ZUMA_DATA_DIR}/${ZUMA_FOLDER}")
	endforeach()
	set_property(TARGET pvz-portable APPEND PROPERTY LINK_DEPENDS
		"${CMAKE_CURRENT_SOURCE_DIR}/wasm/zuma.js"
	)
	target_link_libraries(pvz-portable PRIVATE
		SDL2_mixer_ext_Static
		${OPENMPT_LIB}
	)
	target_link_options(pvz-portable PRIVATE
		"SHELL:-sUSE_SDL=2"
		"SHELL:-sUSE_ZLIB=1"
		"SHELL:-sUSE_LIBPNG=1"
		"SHELL:-sUSE_LIBJPEG=1"
		"SHELL:-sUSE_OGG=1"
		"SHELL:-sUSE_VORBIS=1"
		"SHELL:-sUSE_MPG123=1"
		"SHELL:-sASYNCIFY"
		"SHELL:-sALLOW_MEMORY_GROWTH=1"
		"SHELL:-sFORCE_FILESYSTEM=1"
		"SHELL:-sEXPORTED_RUNTIME_METHODS=callMain,FS,IDBFS,addRunDependency,removeRunDependency"
		"SHELL:-sINVOKE_RUN=0"
		"SHELL:-lidbfs.js"
		"SHELL:--pre-js ${CMAKE_CURRENT_SOURCE_DIR}/wasm/zuma.js"
		"SHELL:-sSTACK_SIZE=4MB"
		${ZUMA_DATA_OPTIONS}
	)
	set_target_properties(pvz-portable PROPERTIES OUTPUT_NAME ZumaDeluxe SUFFIX ".js")

	# The icon: the frog, from the game's data (wasm/icon.py, which needs Pillow)
	find_package(Python3 REQUIRED COMPONENTS Interpreter)
	add_custom_command(OUTPUT "${CMAKE_BINARY_DIR}/ZumaDeluxe.png"
		COMMAND Python3::Interpreter "${CMAKE_CURRENT_SOURCE_DIR}/wasm/icon.py" "${ZUMA_DATA_DIR}" "${CMAKE_BINARY_DIR}/ZumaDeluxe.png"
		DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/wasm/icon.py" "${ZUMA_DATA_DIR}/images/SMALLFROGonPAD.gif"
		VERBATIM)
	add_custom_target(zuma_icon ALL DEPENDS "${CMAKE_BINARY_DIR}/ZumaDeluxe.png")
else()
	target_link_libraries(pvz-portable PRIVATE
		SDL2_mixer_ext_Static 
		${OPENMPT_LIB} 
		${MPG123_LIB} 
		${VORBIS_LIB} 
		${OGG_LIB} 
		PNG::PNG
		JPEG::JPEG
		ZLIB::ZLIB
		SDL2::SDL2main
		${SDL2_LINK_TARGET}
		Threads::Threads
	)
endif()

if (WIN32)
	if(MSVC)
		target_compile_options(pvz-portable PRIVATE /utf-8)
	endif()

	target_sources(pvz-portable PRIVATE ${CIRCLESHOOT_DIR}/source/CircleShoot/Zuma.rc)

	set_source_files_properties(
		${CIRCLESHOOT_DIR}/source/CircleShoot/Zuma.rc
		PROPERTIES
			COMPILE_DEFINITIONS "APP_ICON_PATH=\"${CIRCLESHOOT_DIR}/source/CircleShoot/Zuma.ico\""
			OBJECT_DEPENDS "${CIRCLESHOOT_DIR}/source/CircleShoot/Zuma.ico"
	)

	target_link_libraries(pvz-portable PRIVATE ws2_32 user32 gdi32 winmm imm32 shlwapi)
	target_compile_definitions(pvz-portable PRIVATE WINDOWS)

	if(NOT CONSOLE)
		if(MSVC)
			set_target_properties(pvz-portable PROPERTIES WIN32_EXECUTABLE TRUE)
		else()
			target_link_options(pvz-portable PRIVATE -mwindows)
		endif()
	endif()
elseif (NINTENDO_SWITCH)
	target_link_libraries(pvz-portable PRIVATE GLESv2 EGL glapi drm_nouveau)

	nx_generate_nacp(pvz-portable.nacp
		NAME "Zuma Portable"
		AUTHOR "ksylvestre"
		VERSION "0.1"
	)

	nx_create_nro(pvz-portable
		NACP pvz-portable.nacp
		ICON ${CMAKE_CURRENT_SOURCE_DIR}/icon-switch.jpg
	)
elseif (NINTENDO_3DS)
	target_link_libraries(pvz-portable PRIVATE citro3d shaders)

	ctr_generate_smdh(pvz-portable.smdh
		NAME "PvZ Portable"
		DESCRIPTION "A community-driven re-implementation of Plants vs. Zombies GOTY Edition"
		AUTHOR "wszqkzqk, etc., a community-driven port"
		VERSION "0.1"
		ICON "${CMAKE_CURRENT_SOURCE_DIR}/icon-3ds.png"
	)

	ctr_create_3dsx(pvz-portable
		SMDH pvz-portable.smdh
	)
elseif (ANDROID)
	target_link_libraries(pvz-portable PRIVATE GLESv2 EGL android log)
	set_target_properties(pvz-portable PROPERTIES OUTPUT_NAME "main")
elseif (IOS)
	target_link_libraries(pvz-portable PRIVATE
		"-framework Foundation"
		"-framework UIKit"
		"-framework OpenGLES"
		"-framework QuartzCore"
		"-framework CoreGraphics"
		"-framework CoreMotion"
		"-framework GameController"
		"-framework AVFoundation"
		"-framework AudioToolbox"
		"-framework Metal"
	)

	set_target_properties(pvz-portable PROPERTIES
		MACOSX_BUNDLE TRUE
		MACOSX_BUNDLE_GUI_IDENTIFIER "io.github.wszqkzqk.pvz-portable"
		MACOSX_BUNDLE_BUNDLE_NAME "PvZ Portable"
		MACOSX_BUNDLE_BUNDLE_VERSION "0.1"
		MACOSX_BUNDLE_SHORT_VERSION_STRING "0.1"
		MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/ios/Info.plist.in"
		XCODE_ATTRIBUTE_TARGETED_DEVICE_FAMILY "1,2"
		XCODE_ATTRIBUTE_IPHONEOS_DEPLOYMENT_TARGET "15.0"
		XCODE_ATTRIBUTE_PRODUCT_BUNDLE_IDENTIFIER "io.github.wszqkzqk.pvz-portable"
		XCODE_ATTRIBUTE_CODE_SIGN_IDENTITY "-"
		XCODE_ATTRIBUTE_ASSETCATALOG_COMPILER_APPICON_NAME "AppIcon"
	)

	# Add launch storyboard to the bundle
	if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/ios/LaunchScreen.storyboard")
		target_sources(pvz-portable PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/ios/LaunchScreen.storyboard")
		set_source_files_properties("${CMAKE_CURRENT_SOURCE_DIR}/ios/LaunchScreen.storyboard"
			PROPERTIES MACOSX_PACKAGE_LOCATION Resources)
	endif()

	# Add asset catalog (app icon)
	if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/ios/Assets.xcassets")
		target_sources(pvz-portable PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/ios/Assets.xcassets")
		set_source_files_properties("${CMAKE_CURRENT_SOURCE_DIR}/ios/Assets.xcassets"
			PROPERTIES MACOSX_PACKAGE_LOCATION Resources)
	endif()
endif()
