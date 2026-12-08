# Headless host regression only; keep the desktop toolchain unchanged.
include("${CMAKE_CURRENT_LIST_DIR}/../../cmake/sdl.cmake")
set(SDL_UNIX_CONSOLE_BUILD ON CACHE BOOL "" FORCE)
set(SDL_X11 OFF CACHE BOOL "" FORCE)
set(SDL_WAYLAND OFF CACHE BOOL "" FORCE)
set(SDL_KMSDRM OFF CACHE BOOL "" FORCE)
