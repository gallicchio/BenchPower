"""Can the tests of the board's own files fail? ../../test/test_mutants.py breaks the firmware's core, which the quick simulator runs. hal_rp2350.c and main.c
run only here, on the emulated chip: each line below breaks one of them, builds the program for the chip again, and runs the test that is there to notice.

One test for all of them, one after the other: they share one build."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.dirname(os.path.dirname(HERE))

MUTANTS = [     # what is broken, the file, what stands there, what stands there instead, who must notice (pytest's -k)
    ("no pull-up at the debug UART's input", "hal_rp2350.c", "    gpio_pull_up(PIN_DBG_RX);\n", "", "test_an_empty_debug_socket and 32000"),
    ("characters that found no room are forgotten", "hal_rp2350.c", "/* full: the line that this belongs to is spoilt */\n        dbg_lost = true;", "\n", "test_more_than_the_board_can_keep"),
    ("a character without a stop bit is taken", "hal_rp2350.c", "        if (d & (UART_UARTDR_BE_BITS | UART_UARTDR_PE_BITS | UART_UARTDR_FE_BITS | 0x80)) {", "        if (0) {", "test_a_damaged_line"),
    ("each answer waits anew for a PC that has stopped reading", "hal_rp2350.c", "} else if (unread || time_us_64()", "} else if ((unread && 0) || time_us_64()", "test_a_pc_that_stops_reading"),
    ("USB waits for a dead bus", "hal_rp2350.c", "    usb_task();                                         /* on a dead bus", "                                                        /* on a dead bus", "test_a_pc_finds_it"),
    ("a bus that the block takes for busy stays so", "hal_rp2350.c", "        if (!late && !(i->hw->status", "        if ((!late || 1) && !(i->hw->status", "test_a_start_without"),
    ("the block runs while its pins are taken away", "hal_rp2350.c", "    i2c_deinit(i);\n", "    i2c_init(i, I2C_HZ);\n    (void)0;\n#define i2c_init(...) (void)0\n", "test_a_start_without"),
    ("the debug UART is never read", "main.c", "(c = hal_debug_get()) != -1;", "(c = hal_debug_get()) != -1 && 0;", "test_the_debug_uart_takes"),
    ("the ROM takes over with the outputs on, though they are to drop", "hal_rp2350.c", "    if (kept.drop_with_host || kept.watch_s) {", "    if (0) {", "test_the_rom_keeps and True and command"),
    ("the ROM takes over with the outputs on, under a watch", "hal_rp2350.c", "    if (kept.drop_with_host || kept.watch_s) {", "    if (kept.drop_with_host) {", "test_the_rom_keeps and watch and command"),
]


def test_each_is_noticed(tmp_path):
    for d in ("src", "boards"):
        shutil.copytree(os.path.join(FIRMWARE, d), tmp_path / d)
    shutil.copy(os.path.join(FIRMWARE, "CMakeLists.txt"), tmp_path)
    os.symlink(os.path.join(FIRMWARE, ".deps"), tmp_path / ".deps")
    out, env = str(tmp_path / "build"), dict(os.environ, PATH="/usr/bin:/bin:" + os.environ.get("PATH", ""))
    make = lambda: subprocess.run(["cmake", "--build", out, "-j", "6"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)        # noqa: E731
    r = subprocess.run(["cmake", "-S", str(tmp_path), "-B", out, "-DPICO_TOOLCHAIN_PATH=/usr", "-DCMAKE_BUILD_TYPE=Release"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
    tests = lambda who: subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-k", who, HERE, "--ignore", os.path.abspath(__file__)],       # noqa: E731
                                       env=dict(os.environ, BENCHPOWER_ELF=os.path.join(out, "benchpower.elf")), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
    r = make()
    assert r.returncode == 0, r.stdout[-3000:]
    r = tests("test_a_damaged_line")                # as it is, built here, it passes: what fails below fails for the line that was changed
    assert r.returncode == 0, r.stdout[-3000:]
    unseen = []
    for what, file, old, new, who in MUTANTS:
        path = tmp_path / "src" / file
        text = open(os.path.join(FIRMWARE, "src", file)).read()
        assert text.count(old) == 1, "the firmware has changed: the line of '%s' has to follow" % what
        path.write_text(text.replace(old, new))
        r = make()
        assert r.returncode == 0, "%s: %s" % (what, r.stdout[-3000:])
        path.write_text(text)
        r = tests(who)
        print("%s: %s" % (what, r.stdout.strip().splitlines()[-1]))
        if r.returncode != 1:                       # 1: tests ran and one failed; 5 would be: no such test
            unseen.append("%s (%s): %s" % (what, who, r.stdout[-1500:]))
    assert not unseen, "\n".join(unseen)
