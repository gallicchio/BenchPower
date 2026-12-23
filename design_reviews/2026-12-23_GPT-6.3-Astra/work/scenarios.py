"""BenchPower host simulator only. Never open a physical port."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent/'project/firmware/test'))
from simboard import Board

def run(title, steps):
    print('\n'+title)
    with Board() as b:
        for command in steps.split('|'):
            op = command[0]
            print(command, end=' -> ', flush=True)
            if op == '@':
                print(b.side(command[1:]))
            elif op == '=':
                print(b.state()['outlets'][command[1:]])
            elif '?' in command:
                print(b.ask(command))
            else:
                b.send(command)
                print(b.errors())
        print('queue', b.errors(), 'sim flags', b.breaches())

high = ':SUPP:CEIL 1,20;:SUPP:VOLT 1,20;:SUPP:CURR 1,3;:SUPP 1 ON|@skip 100|'
run('Down-ramp',high+':SUPP:RAMP 1,0.1;:SUPP:VOLT 1,5;:SUPP:CURR 1,5;:SUPP:RAMP 1,0|@load SUP1 4.2|@skip 1000|:BUDG?|:SUPP:MODE? 1|:SUPP:VOLT? 1|=SUP1')
run('Lock across controller restart',high+':PORT:UNL 5,ON|@restart|:PORT:UNL? 5|:SUPP:RAMP 1,0.1;:SUPP:VOLT 1,5;:PORT:SOUR 5,SUPP;:PORT 5 ON|@skip 120|:PORT:UNL? 5|=USB5')
run('Lost live converter at adoption',high+'@dead B 0x74|@restart|@skip 200|:SUPP? 1|:BUDG?|=SUP1')
run('Ceiling across restart',':SUPP:CEIL 1,3.3;:SUPP:VOLT 1,3.3;:SUPP 1 ON|@restart|:SUPP:CEIL? 1|:SUPP:VOLT 1,5|@skip 100|=SUP1')
run('Current codes',':SUPP:VOLT 1,3.3;:SUPP:CURR 1,0.020|:SUPP 1 ON|:SUPP:CURR 1,0.026;:SUPP 1 ON|@load SUP1 40|@skip 200|:SUPP:CURR? 1|=SUP1')
with Board() as b:
    b.do(':HOST:LOST DROP;:OUTP 1 ON')
    b.side('host off')
    b.side('skip 4600')
    b.send(':OUTP:CYCL 1,900')
    b.side('skip 6000')
    b.side('skip 1000')
    print('Host absent after DROP during CYCLE: OUT1',b.volts('OUT1'))
    print('reset count',b.state()['resets'])
    b.side('host on')
    print(b.ask(':OUTPUT? 1'),b.errors())
with Board() as b:
    print('Ambiguous short form',b.fails(':OUTP? 1'),b.ask(':OUTP?'),b.ask(':OUTPUT? 1'))
run('Invalid NTC',':OUTP 1 ON|@temp 2 999|@skip 2300|*TST?|:OUTPUT? 1|=OUT1')
run('Marker', '@cc 5 A 5100|@cc 5 B 1000|:PORT 5 ON|:PORT:ATT? 5|:PORT:LEV? 5')
run('ADC2 lost after initialization','@vin 9 12|:MEAS:IN? 9|@dead ADC 2|:MEAS:IN? 9|*TST?')
run('Missing shared protection',':OUTP 1 ON|@dead B 0x4a|@skip 1000|:OUTPUT? 1|=OUT1')
run('Dependent monitor lost on reboot',':OUTP:LIM 1,0.1;:OUTP 1 ON|@forget B 0x40|@restart|@skip 300|:OUTP:LIM? 1|=OUT1')
