# BenchPower's firmware for another board's RP2354A, with no pin driven: README.md. `python3 firmware/build.py --owl` runs this.
cmake_minimum_required(VERSION 3.13)
get_filename_component(SDK_HERE ${CMAKE_CURRENT_LIST_DIR}/../.deps/pico-sdk REALPATH)
set(PICO_SDK_PATH ${SDK_HERE} CACHE PATH "the Pico SDK")
set(PICO_PLATFORM rp2350-arm-s)
set(PICO_BOARD benchpower_on_owl)
set(PICO_BOARD_HEADER_DIRS ${CMAKE_CURRENT_LIST_DIR}/boards)
set(PICO_NO_PICOTOOL 1)
include(${PICO_SDK_PATH}/pico_sdk_init.cmake)

project(benchpower_owl C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()

set(SRC ${CMAKE_CURRENT_LIST_DIR}/../src)
set(TEST ${CMAKE_CURRENT_LIST_DIR}/../test)
set(CORE analog board board_tables commands errors inputs lines monitor outlet panel settings supply util)
list(TRANSFORM CORE PREPEND ${SRC}/)
list(TRANSFORM CORE APPEND .c)
set(OURS ${CORE} ${SRC}/hal_rp2350.c ${SRC}/main.c ${SRC}/usb_descriptors.c)
set(THEIRS ${CMAKE_CURRENT_LIST_DIR}/guard.c ${CMAKE_CURRENT_LIST_DIR}/owl.c ${CMAKE_CURRENT_LIST_DIR}/partner.c ${TEST}/board_model.c)
set(RESET ${PICO_SDK_PATH}/src/rp2_common/pico_stdio_usb/reset_interface.c)
add_executable(benchpower_owl ${OURS} ${THEIRS} ${RESET})
target_include_directories(benchpower_owl PRIVATE ${CMAKE_CURRENT_LIST_DIR} ${SRC} ${TEST} ${PICO_SDK_PATH}/src/rp2_common/pico_stdio_usb/include)
target_compile_definitions(benchpower_owl PRIVATE               # ../CMakeLists.txt's, all of them
    PICO_STDIO_USB_ENABLE_RESET_VIA_VENDOR_INTERFACE=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_RESET_TO_BOOTSEL=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_RESET_TO_FLASH_BOOT=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_MS_OS_20_DESCRIPTOR=1
    PICO_STDIO_USB_RESET_BOOTSEL_INTERFACE_DISABLE_MASK=0
    PICO_STDIO_USB_RESET_RESET_TO_FLASH_DELAY_MS=100
    PICO_STDIO_USB_ENABLE_RESET_VIA_BAUD_RATE=0
    PICO_STDIO_USB_RESET_BOOTSEL_FIXED_ACTIVITY_LED=1
    PICO_STACK_SIZE=0x1000
    OWL_BUILD="${OWL_BUILD}"
)
set_source_files_properties(${OURS} ${THEIRS} PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wshadow;-Werror")
set(FIRST ${CMAKE_CURRENT_LIST_DIR}/guard.h)
set_source_files_properties(${SRC}/hal_rp2350.c PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wshadow;-Werror;-DOWL_HAL;-include;${FIRST}")
set_source_files_properties(${SRC}/main.c PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wshadow;-Werror;-DOWL_MAIN;-include;${FIRST}")
set_source_files_properties(${TEST}/board_model.c PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-include;${CMAKE_CURRENT_LIST_DIR}/model.h")
target_link_libraries(benchpower_owl pico_stdlib pico_unique_id pico_usb_reset_interface hardware_adc hardware_dma hardware_flash hardware_i2c hardware_pio hardware_spi
    hardware_uart hardware_watchdog tinyusb_device)
pico_enable_stdio_uart(benchpower_owl 0)
pico_enable_stdio_usb(benchpower_owl 0)
target_link_options(benchpower_owl PRIVATE "LINKER:-Map=benchpower_owl.map" "LINKER:--wrap=rom_reset_usb_boot_extra" "LINKER:--wrap=main")
