"""Review-only host PTYs. Run from the review root, after building the project."""
import os
from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent
candidate = sys.argv[1:] == ['--candidate']
fw = work.parent/'project'/('build/review-change/firmware' if candidate else 'firmware')
sys.path.insert(0, str(fw/'test'))
from simboard import Board

sim = work/'big'/('candidate-sim' if candidate else 'review-sim')
core = sorted(str(p) for p in (fw/'src').glob('*.c')
              if p.name not in ('main.c', 'usb_descriptors.c', 'hal_rp2350.c'))
subprocess.run(['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-I'+str(fw/'src'), '-I'+str(fw/'test'),
                '-o', str(sim), str(work/'inject.c'), *core, '-lm', '-lutil'], check=True)

if candidate:
    os.environ['REVIEW_CASE'] = 'no-preflight'
    with Board(sim=str(sim)) as b:
        b.side('back SUP1 12')
        b.side('skip 100')
        b.do(':SUPP:VOLT 1,3.3')
        assert b.fails(':SUPP 1 ON') == -240
        assert b.ask(':SUPP? 1') == 'OFF' and not b.state()['converting'][0]
        print('Failed SUP1 reading: -240, OE=0; external volts', b.volts('SUP1'))
    os.environ['REVIEW_CASE'] = 'not-ready'
    with Board(sim=str(sim)) as b:
        b.side('vin 9 12')
        assert b.fails(':MEAS:IN? 9') == -240
        print('ADC2 not ready: -240, no reported sample')
    sys.exit(0)

def run(label, commands, case=''):
    print('\n'+label, 'instrumented: '+case if case else 'stock')
    os.environ['REVIEW_CASE'] = case
    with Board(sim=str(sim if case else fw/'build-host/benchpower-sim')) as b:
        for op in commands.split('|'):
            print(op, end=' -> ', flush=True)
            if op[0] == '@':
                print(b.side(op[1:]))
            elif op[0] == '=':
                state = b.state()
                print(state['outlets'][op[1:]], 'OE', state['converting'], 'unlock', state['unlocked'])
            elif op[0] == '>':
                b.send(op[1:])
                print('queued')
            elif op[0] == '!':
                print('error', b.fails(op[1:]))
            elif '?' in op:
                print(b.ask(op))
            else:
                b.send(op)
                print(b.errors())
        print('queue', b.errors(), 'sim flags', b.breaches() or 'none')

high = ':SUPP:CEIL 1,20;:SUPP:VOLT 1,20;:SUPP:CURR 1,3;:SUPP 1 ON|@skip 100|'
low = ':SUPP:CEIL 1,20;:SUPP:VOLT 1,5;:SUPP:CURR 1,3;:SUPP 1 ON|@skip 100|'
stress = ':SUPP:CURR 1,5|@load SUP1 4.2|@skip 500|:SUPP:VOLT? 1|:BUDG?|=SUP1'
if sys.argv[1:] == ['--followup']:
    for offer in ('3', '1.5', '3,A', 'OFF'):
        cc = ':PORT:CC? 5;:PORT:LEV? 5'
        if offer in ('3', '1.5'):
            cc += ';:PORT:ATT? 5'
        run('Retained CC', '@cc 5 A 5100|@cc 5 B 1000|:PORT:CC 5,'+offer+';:PORT 5 ON|@skip 100|'+cc+
            '|@restart|@skip 100|:PORT:CC? 5;:PORT:LEV? 5;:PORT:ATT? 5')
    run('HOT rearm', ':SUPP:VOLT 1,3.3;:SUPP 1 ON|@temp 2 70|@skip 1200|:SUPP? 1|:OUTP 1 ON|@skip 100|=OUT1|'
        '@skip 1000|:OUTP? 1|=OUT1|@temp 2 60|@skip 1100|:OUTP 1 ON|@skip 1700|:OUTP? 1|=OUT1')
    run('Auxiliary heat', ':CONT 1 CLOSE;:QWI:POW 1,ON|@temp 3 100|@skip 2500|:CONT? 1;:QWI:POW? 1')
    for v in ('5.49', '5.5'):
        run('Lock boundary', ':SUPP:CEIL 1,6;:SUPP:VOLT 1,'+v+';:SUPP 1 ON;:PORT:SOUR 5,SUPP|@skip 100|'
            ':MEAS:VOLT? SUP1|:PORT 5 ON|:PORT? 5|=USB5')
    run('Live undervoltage', low+':PORT:SOUR 5,SUPP;:PORT 5 ON|@skip 100|:SUPP:VOLT 1,1|'
        ':PORT? 5|@skip 3800|:PORT? 5;:SUPP? 1|=USB5|=SUP1')
    for cmd in (':OUTP 2 ON', ':CONT 2 CLOSE', ':QWI:POW 1,ON', ':PORT:UNL 5,ON'):
        run('Same-line cancellation', '@press 300|:CONT:PULS 1,900;'+cmd+'|:CONT? 1;:CONT? 2;:QWI:POW? 1;:PORT:UNL? 5;:OUTP? 2')
    run('OVP', ':SUPP:VOLT 1,3.3;:SUPP 1 ON|@skip 100|@back SUP1 24|@skip 300|:SUPP:MODE? 1;:SUPP? 1|'
        '=SUP1|:SYST:ERR?|@skip 300|:SYST:ERR?|@back SUP1 0|@skip 2400|=SUP1|@back SUP1 24|@skip 300|:SYST:ERR?')
    run('State vs count', ':OUTP 1 ON|:OUTP?;:OUTPUTS?;:OUTPUT? 1')
    sys.exit(0)

run('Direction update', ':OUTP 1 OFF|@skip 100|:OUTP? 1|=OUT1', 'reset-gap')
run('Monitor guard', ':OUTP:LIM 1,0.1;:OUTP 1 ON|@skip 100|@load OUT1 24|@skip 1000|:OUTP:LIM? 1|:OUTP? 1|=OUT1', 'no-mask')
run('Prebias', '@back SUP1 12|@skip 100|:SUPP:VOLT 1,3.3;:SUPP 1 ON|@skip 100|:SUPP? 1|=SUP1', 'no-preflight')
run('Lost DRDY', '@vin 9 12|:MEAS:IN? 9', 'not-ready')
run('One bad adoption bit', high+'@restart|:SUPP:CEIL? 1|'+stress, 'adopt-bit')
run('Uncertain voltage commit', low+':SUPP:VOLT 1,20|@skip 100|'+stress, 'lost-result')
run('Down ramp', high+':SUPP:RAMP 1,0.1;:SUPP:VOLT 1,5;:SUPP:CURR 1,5|:BUDG?|:SUPP:RAMP 1,0|@skip 40|:BUDG?|=SUP1')
run('Fast down', high+':SUPP:VOLT 1,5;:SUPP:CURR 1,5|:BUDG?|:SUPP:MODE? 1|=SUP1')
run('Orphan unlock', high+':PORT:UNL 5,ON|@restart|:PORT:UNL? 5|:SUPP:RAMP 1,0.1;:SUPP:VOLT 1,5;:PORT:SOUR 5,SUPP;:PORT 5 ON|@skip 120|=USB5')
run('Lost converter', high+'@dead B 0x74|@restart|@skip 200|:SUPP? 1|:BUDG?|=SUP1')
run('Normal stop', high+':SUPP 1 OFF|=SUP1')
run('External drive', high+'@back SUP1 12|:SUPP 1 OFF|:SUPP? 1|=SUP1')
run('Lost monitor', ':OUTP:LIM 1,0.1;:OUTP 1 ON|@forget B 0x40|@restart|@skip 300|:OUTP? 1|=OUT1')
run('Shared silent', ':OUTP 1 ON|@dead B 0x4a|@skip 1000|:OUTP? 1|=OUT1')
run('Broken NTC', ':OUTP 1 ON|@temp 3 999|@skip 3500|:OUTP? 1|=OUT1|:OUTP 1 ON')
run('Host absent on entry', ':HOST:LOST DROP;:OUTP 1 ON|@host off|@restart|@skip 6100|=OUT1|@host on|:OUTP? 1')
run('In-flight and queued', ':OUTP 1 ON|@press 300|>:OUTP:CYCL 1,700;:OUTP 3 ON|>:OUTP 2 ON|:OUTP?|@skip 100|=OUT2')
run('Limit granularity', ':SUPP:CURR 1,0.020|:SUPP:CURR 1,0.026|:SUPP:CURR 1,0.0999|:SUPP:CURR? 1|:SUPP:CURR 1,0.079|:SUPP:CURR? 1')
run('Short forms', ':OUTP? 1|:OUTPUT? 1|:OUTPUTS?')
run('Marker', '@cc 5 A 5100|@cc 5 B 1000|:PORT 5 ON|:PORT:ATT? 5|:PORT:LEV? 5')
run('ADC lost', '@vin 9 12|:MEAS:IN? 9|@dead ADC 2|!:MEAS:IN? 9')
run('Reset branch', ':PORT 5 OFF;:SUPP:VOLT 1,5;:SUPP 1 ON|@noreset 4|:OFF|=SUP1|=USB5')
with Board(sim=str(fw/'build-host/benchpower-sim')) as b:
    print('\nCeiling staircase stock')
    b.do(':SUPP:CEIL 1,3.3;:SUPP:VOLT 1,3.3;:SUPP 1 ON')
    for i in range(5):
        b.side('skip 100')
        b.side('restart')
        cap = b.ask(':SUPP:CEIL? 1')
        print(i+1, 'actual', b.volts('SUP1'), 'adopted', b.ask(':SUPP:VOLT? 1'), 'ceiling', cap, b.errors())
        b.do(':SUPP:VOLT 1,'+cap)
    print('end', b.volts('SUP1'))
