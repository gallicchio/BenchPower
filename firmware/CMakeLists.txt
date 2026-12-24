# BenchPower's firmware: Pico SDK 2 and TinyUSB, for the RP2354A. Not called by hand: `python3 firmware/build.py` finds the compiler and
# the SDK, runs this, and makes the .uf2 from what comes out.
cmake_minimum_required(VERSION 3.13)

# its real path: in a reviewer's clone .deps/pico-sdk is a link, and the SDK's own cmake cannot configure through one a second time
get_filename_component(SDK_HERE ${CMAKE_CURRENT_LIST_DIR}/.deps/pico-sdk REALPATH)
set(PICO_SDK_PATH ${SDK_HERE} CACHE PATH "the Pico SDK")
set(PICO_PLATFORM rp2350-arm-s)
set(PICO_BOARD benchpower)
set(PICO_BOARD_HEADER_DIRS ${CMAKE_CURRENT_LIST_DIR}/boards)
set(PICO_NO_PICOTOOL 1)
include(${PICO_SDK_PATH}/pico_sdk_init.cmake)

project(benchpower C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()

# the core, which the simulator runs as well, and the hardware's own three files
set(CORE analog board board_tables commands errors inputs lines monitor outlet panel settings supply util)
list(TRANSFORM CORE PREPEND src/)
list(TRANSFORM CORE APPEND .c)
set(OURS ${CORE} src/hal_rp2350.c src/main.c src/usb_descriptors.c)
set(RESET ${PICO_SDK_PATH}/src/rp2_common/pico_stdio_usb/reset_interface.c)
add_executable(benchpower ${OURS} ${RESET})
target_include_directories(benchpower PRIVATE src ${PICO_SDK_PATH}/src/rp2_common/pico_stdio_usb/include)
target_compile_definitions(benchpower PRIVATE
    PICO_STDIO_USB_ENABLE_RESET_VIA_VENDOR_INTERFACE=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_RESET_TO_BOOTSEL=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_RESET_TO_FLASH_BOOT=1
    PICO_STDIO_USB_RESET_INTERFACE_SUPPORT_MS_OS_20_DESCRIPTOR=1
    PICO_STDIO_USB_RESET_BOOTSEL_INTERFACE_DISABLE_MASK=0
    PICO_STDIO_USB_RESET_RESET_TO_FLASH_DELAY_MS=100
    PICO_STDIO_USB_ENABLE_RESET_VIA_BAUD_RATE=0
    PICO_STDIO_USB_RESET_BOOTSEL_FIXED_ACTIVITY_LED=1       # and no pin is named: or the PC's request could make the ROM blink any pin of ours
    PICO_STACK_SIZE=0x1000                  # all of SCRATCH_Y, not the SDK's 2 KB
)
# our own files: every warning is an error. The SDK's are left as they are
set_source_files_properties(${OURS} PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wshadow;-Werror;-fstack-usage")
target_link_libraries(benchpower
    pico_stdlib
    pico_unique_id
    pico_usb_reset_interface
    hardware_adc
    hardware_flash
    hardware_i2c
    hardware_pio
    hardware_spi
    hardware_uart
    hardware_watchdog
    tinyusb_device
)
pico_enable_stdio_uart(benchpower 0)
pico_enable_stdio_usb(benchpower 0)
target_link_options(benchpower PRIVATE "LINKER:-Map=benchpower.map" "LINKER:--wrap=rom_reset_usb_boot_extra")          # hal_rp2350.c: what happens before the ROM
