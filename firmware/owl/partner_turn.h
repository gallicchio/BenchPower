/* partner_turn.h: one turn of the partner on an I2C bus (partner.c; tried against a model of the RP2350's I2C block by test_partner.py). Whoever includes it
 * says how a wire is looked at and set, let_go(pin) and wire(pin, high), and where its memory is, PARTNER_MEMORY.
 *
 * The order of the two writes matters. The block lets SDA change 0.3 us after SCL falls, so one turn often finds both changed. If SDA went back first, the block
 * would see it move while SCL is still high: a START of somebody else, and it gives the bus up after two clocks (seen on the owl, second run, 2026-12-25).
 * And a turn has to be short: from about 0.7 us on the model loses transfers even so. A wire is written only when it changes. */
#define IDLE 0
#define ADDRESS 1
#define TAKE 2
#define GIVE 3
#define DEAF 4                      /* somebody else is spoken to: until the next START */
static struct {
    int now;
    bool scl_was, sda_was, from_was, mine;                  /* from_was: what the other end did with SDA; mine: this end lets SDA go */
    unsigned phase, bit;
    uint8_t sh;
} at PARTNER_MEMORY = {.now = -1};

static inline void __attribute__((always_inline)) turn(void)
{
    partner.turns++;
    const int p = partner.sda;
    if (p != at.now) {
        if (at.now >= 0)
            wire(at.now, true), wire(at.now + 1, true);
        if (p >= 0)
            wire(p, true), wire(p + 1, true);
        at.now = p;
        at.scl_was = at.sda_was = at.from_was = at.mine = true;
        at.phase = IDLE;
        partner.on = p;
    }
    if (p < 0)
        return;
    const bool from_sda = let_go(p);        /* first: SDA may change as soon as SCL is low */
    const bool scl = let_go(p + 1), sda = from_sda && at.mine;
    if (scl == at.scl_was && from_sda == at.from_was)
        return;
    if (!scl && at.scl_was)
        wire(p + 1, false);                                /* before SDA */
    if (scl && at.scl_was) {
        if (at.sda_was && !sda)
            at.phase = ADDRESS, at.bit = 0, at.sh = 0, at.mine = true, partner.starts++;
        else if (!at.sda_was && sda)
            at.phase = IDLE, partner.stops++;
    } else if (scl) {                                   /* SCL rises: a bit stands */
        if (at.phase == ADDRESS || at.phase == TAKE)
            at.sh = at.bit < 8 ? (uint8_t)(at.sh << 1 | sda) : at.sh, at.bit++;
        else if (at.phase == GIVE && ++at.bit == 9)
            at.sh = sda;                                   /* their acknowledge; low: one more */
    } else if (at.scl_was) {                               /* SCL falls: the next bit is put there */
        if (at.bit == 8) {
            if (at.phase == ADDRESS) {
                if (partner.answers && at.sh >> 1 == partner.addr)
                    at.mine = false;
                else
                    at.phase = DEAF;
            } else if (at.phase == TAKE) {
                if (partner.n_got < sizeof partner.got)
                    partner.got[partner.n_got++] = at.sh;
                at.mine = false;
            } else {
                at.mine = true;
            }
        } else if (at.bit == 9) {
            at.bit = 0;
            at.mine = true;
            if (at.phase == ADDRESS)
                at.phase = at.sh & 1 ? GIVE : TAKE, at.sh = 0;
            else if (at.phase == GIVE && at.sh)
                at.phase = DEAF;
            if (at.phase == GIVE) {
                at.sh = partner.give = (uint8_t)(partner.give * 5 + 0x35);     /* never the same twice in 256 */
                at.mine = at.sh >> 7;
                partner.n_gave++;
            }
        } else if (at.phase == GIVE) {
            at.mine = at.sh >> (7 - at.bit) & 1;
        }
    }
    const bool then = from_sda && at.mine;
    if (then != at.sda_was)
        wire(p, then);
    if (scl && !at.scl_was)
        wire(p + 1, true);                                 /* after SDA */
    at.scl_was = scl;
    at.sda_was = then;
    at.from_was = from_sda;
}
