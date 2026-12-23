# Do the parts fit their footprints?

Written by `tools/check_lands.py`. 107 kinds of part on 51 footprints: 0 errors, 22 notes.

```
note  3u3            C42411119  L_Abracon_AOTA-B201610_RPi                     land: worst pad-centre miss 0.299 mm (pad 2) at 0 deg, 2 pad(s) matched by name
note  RP2354A        C41378174  RP2350A_QFN-60_7x7mm_P0.4mm_RPi                PADS: part has 61 pad position(s), footprint has 69  [the extra positions are the thermal vias in our ground pad]
note  TS5USBC402     C2872261   Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm        NET: cannot fetch footprint for C2872261: easyeda said no for C2872261  [EasyEDA has no pattern; ours is TI's own (SCDS375A page 23)]
note  220u           C72497     CP_Elec_8x10                                   land: worst pad-centre miss 0.474 mm (pad 1) at 0 deg, 2 pad(s) matched by name
note  SS34           C8678      D_SMA                                          land: worst pad-centre miss 0.200 mm (pad 2) at 0 deg, 2 pad(s) matched by name
note  SMBJ15A        C188412    D_SMB                                          land: worst pad-centre miss 0.210 mm (pad 2) at 0 deg, 2 pad(s) matched by name
note  SMBJ24CA       C908853    D_SMB                                          land: worst pad-centre miss 0.390 mm (pad 1) at 0 deg, 2 pad(s) matched by name
note  SMF20A         C353298    D_SOD-123F                                     land: worst pad-centre miss 0.236 mm (pad 2) at 0 deg, 2 pad(s) matched by name
note  4u7            C167230    L_Changjiang_FXL1040                           land: worst pad-centre miss 0.250 mm (pad 1) at 0 deg, 2 pad(s) matched by name
note  3u3            C408483    L_Sunlord_MWSA1004S                            land: worst pad-centre miss 0.250 mm (pad 1) at 0 deg, 2 pad(s) matched by name
note  USB2514B       C16251     QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_ThermalVia PADS: part has 37 pad position(s), footprint has 45  [the extra positions are the thermal vias in our ground pad]
note  INA226         C2653870   MSOP-10_3x3mm_P0.5mm                           land: worst pad-centre miss 0.250 mm (pad 1) at 90 deg, 10 pad(s) matched by name
note  74HC4067       C179326    TSSOP-24_4.4x7.8mm_P0.65mm                     land: worst pad-centre miss 0.160 mm (pad 12) at 90 deg, 24 pad(s) matched by name
note  TCA9539        C131972    TSSOP-24_4.4x7.8mm_P0.65mm                     land: worst pad-centre miss 0.160 mm (pad 12) at 90 deg, 24 pad(s) matched by name
note  AON7544        C315567    VSON-8_3.3x3.3mm_P0.65mm_NexFET                land: worst pad-centre miss 0.405 mm (pad 5) at 90 deg, 5 pad(s) matched by name
note  BAT54C         C37704     SOT-23                                         land: worst pad-centre miss 0.396 mm (pad 3) at 180 deg, 3 pad(s) matched by name
note  SN74AHCT1G125  C7484      SOT-23-5                                       land: worst pad-centre miss 0.196 mm (pad 4) at 180 deg, 5 pad(s) matched by name
note  TPS2553        C55266     SOT-23-6                                       land: worst pad-centre miss 0.213 mm (pad 1) at 180 deg, 6 pad(s) matched by name
note  SN74LV1T34     C78541     SOT-353_SC-70-5                                land: worst pad-centre miss 0.316 mm (pad 4) at 180 deg, 5 pad(s) matched by name
note  BSC014N04LS    C2760081   TDSON-8-1                                      PADS: part has 10 pad position(s), footprint has 5  [JLCPCB draws the drain as four leads and a tab and joins the sources; ours is one drain pad]
note  BSC014N04LS    C2760081   TDSON-8-1                                      LAND: worst pad-centre miss 2.142 mm (pad 5) at 90 deg, 6 pad(s) matched by name  [the miss is the drain pad's centre, for the same reason; the source and gate leads line up]
note  931R           C55585686  R_0402_1005Metric                              NET: cannot fetch footprint for C55585686: easyeda said no for C55585686  [EasyEDA has no pattern; an 0402 resistor]
```
