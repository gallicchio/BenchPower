/* Only the host device model is instrumented. The firmware under test is unchanged. */
#define hal_i2c sim_i2c
#define hal_adc_spi sim_adc_spi
#include "../project/firmware/test/sim_board.c"
#undef hal_i2c
#undef hal_adc_spi

static bool scenario(const char *name)
{
    const char *chosen = getenv("REVIEW_CASE");
    return chosen && !strcmp(chosen, name);
}

bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    static bool injected;
    static double last;
    if (bus == 1 && addr == 0x20 && nw == 3 && w[0] == 6 && !(w[1] & 0x20)
        && !injected && scenario("reset-gap")) {
        fprintf(stderr, "U502 before direction write: latch %04x direction %04x; reset, then write %02x%02x\n",
                x[2].out, x[2].config, w[2], w[1]);
        x[2].out = x[2].config = 0xffff;
        injected = true;
    }
    if (scenario("reset-gap") && (out_v[OUT1] >= last + 1 || (last && !out_v[OUT1]))) {
        fprintf(stderr, "OUT1 %.3f V, firmware on=%d, line=%d\n",
                out_v[OUT1], outlets[OUT1].on, line(w_enable[OUT1]));
        last = out_v[OUT1];
    }
    if (scenario("no-mask") && !injected && line(w_enable[OUT1]) && mon[OUT1].mask) {
        mon[OUT1].mask = 0;
        injected = true;
        fprintf(stderr, "OUT1: 06h only lost\n");
    }
    if (scenario("no-preflight") && bus == 1 && addr == 0x48 && nr == 2 && nw == 1 &&
        w[0] == 1 && conv[0].alive && conv[0].r[6] == 0x30) {
        fprintf(stderr, "SUP1: missing preflight read\n");
        return false;
    }
    bool ok = sim_i2c(bus, addr, w, nw, r, nr);
    if (ok && bus == 1 && addr == 0x74 && nw && !w[0]) {
        if (scenario("adopt-bit") && nr == 7 && !injected) {
            fprintf(stderr, "SUP1: readback of REF high %02x -> %02x\n", r[1], r[1] ^ 2);
            r[1] ^= 2;
            injected = true;
        }
        if (scenario("lost-result") && nw == 3 && (conv[0].r[6] & 0x80)) {
            fprintf(stderr, "SUP1: REF accepted, transfer reported failed\n");
            return false;
        }
    }
    return ok;
}

void hal_adc_spi(unsigned c, const uint8_t *out, uint8_t *in, size_t n)
{
    if (scenario("not-ready") && c == 1 && adc[c].answer == 0x01ff)
        adc[c].answer = 0x0100;
    sim_adc_spi(c, out, in, n);
}
