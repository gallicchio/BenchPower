# Named to cmake as CMAKE_PROJECT_debugprobe_INCLUDE by firmware/build.py: adds this board's one file to Raspberry Pi's debugprobe, whose own files stay as
# they are. Deferred, because the target is made after project(); EVAL, so that the directory is this file's and not the one cmake is in by then.
cmake_language(EVAL CODE "cmake_language(DEFER DIRECTORY \"${CMAKE_SOURCE_DIR}\" CALL target_sources debugprobe PRIVATE \"${CMAKE_CURRENT_LIST_DIR}/benchpower_probe.c\")")
