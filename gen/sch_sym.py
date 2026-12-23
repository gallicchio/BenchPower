#!/usr/bin/env python3
"""How each chip's symbol is arranged: which pins on which side, in what order, with what gaps.

What comes in is on the left, what goes out on the right, supplies on top, grounds below, and empty places (None) where a
pin's line carries parts that need the room. Only pin NUMBERS are given: names and types come from gen/lib.py, and
sch.define() stops if a pin is missing or is there twice. A part with no entry is arranged by the kinds of its pins.
"""
import sch

N = None
A = sch.ARR


def gap(n):
    return [N] * n


GP = [2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19, 27, 28, 29, 31, 32, 33, 34, 35, 36, 37, 40, 41, 42, 43]
A["TPS259474L"] = dict(w=50.8, left=["5"] + gap(6) + ["1"] + gap(11) + ["2"], right=["6", N, "3"],
                       bottom=["8", "4", "7", "9", "10"], bottom_x=[-10.16, -7.62, 0, 10.16, 20.32])
A["INA226"] = dict(w=20.32, top=["10", "9", "8"], top_x=[-3.81, 3.81, 6.35], left=gap(2) + ["3"], right=["6"] + gap(4) + ["4", "5", N, "1", N, "2"],
                   bottom=["7"])
A["TS5USBC402"] = dict(w=22.86, left=["C3", "C2"] + gap(2) + ["C4", "C1"] + gap(7) + ["B4"] + gap(3) + ["A1", "B2"],
                       right=["A2"] + gap(6) + ["A3"] + gap(3) + ["A4"], top=["B1"], bottom=["B3"])
A["USB-C"] = dict(w=22.86, left=["A4", "A9", "B4", "B9"] + gap(3) + ["A6", "B6"] + gap(5) + ["A7", "B7"] + gap(2) + ["A8", "B8"],
                  right=["A5"] + gap(17) + ["B5"], bottom=["A1", "A12", "B1", "B12", "SH"])
A["USB-A"] = dict(w=15.24, left=["1"] + gap(6) + ["3"] + gap(6) + ["2"], bottom=["4", "SH"], bottom_x=[-2.54, 2.54])
A["5.5x2.1"] = dict(w=15.24, left=["1", N, "2", "3"])
A["5.08 2P"] = dict(w=15.24, left=["1", N, "2"])
A["XT60"] = dict(w=15.24, right=["2", N, "1"])
A["SH 1x3"] = dict(w=12.7, left=["1", "2", "3", "MP"])
A["Qwiic"] = dict(w=12.7, left=["2", "3", "4"], bottom=["1", "MP"])
A["2x8"] = dict(w=20.32, left=[str(k) for k in range(1, 17, 2)], right=[str(k) for k in range(2, 17, 2)])
A["WS2812B-2020"] = dict(w=12.7, left=["3"], right=["1"], top=["4"], bottom=["2"])
A["USB2514B"] = dict(w=86.36, left=["31", "30"] + gap(2) + ["27", "26"] + gap(5) + ["33"] + gap(3) + ["32"],
                     right=["2", "1", N, "4", "3", N, "7", "6", N, "9", "8"], top=["5", "10", "29", "36", "15", "23"],
                     bottom=["37", "11", "35", "14", "34", "28", "22", "24", "25"], bottom_x=[-40.64, -38.1, -30.48, -20.32, -10.16, 0, 10.16, 20.32, 30.48],
                     hide="nc")
A["ADuM3165"] = dict(w=40.64, left=["8", "9"] + gap(5) + ["5"] + gap(3) + ["6"], right=["12", "13", N, N, "14"], top=["1", "3", "18", "20"],
                     top_x=[-15.24, -7.62, 7.62, 12.7], bottom=["2", "4", "7", "10", "11", "15", "16", "17", "19"],
                     bottom_x=[-17.78, -15.24, -12.7, -10.16, 2.54, 5.08, 7.62, 10.16, 12.7])
A["USBLC6-2SC6"] = dict(w=15.24, left=["1", "3"], right=["6", "4"], top=["5"], bottom=["2"])
A["SRV05-4"] = dict(w=15.24, left=["1", "3", "4", "6"], top=["5"], bottom=["2"])
A["TPS55288"] = dict(w=106.68, left=["2"] + gap(2) + ["23"] + gap(2) + ["1"] + gap(5) + ["3"] + gap(6) + ["4"] + gap(8) + ["5", "6"],
                     right=["21", "25"] + gap(4) + ["11", "26", "12"] + gap(7) + ["13", N, "14", "16"], top=["22", "20"], top_x=[-43.18, 43.18],
                     bottom=["9", "24", "10", "7", "8", "15", "17", "18", "19"], bottom_x=[-48.26, -45.72, -43.18, -40.64, -27.94, -15.24, -2.54, 10.16, 35.56])
A["LM74800"] = dict(w=88.9, top=["2", "1", "12", "10", "11", "8", "9"], top_x=[-38.1, -30.48, -20.32, -15.24, -5.08, 27.94, 40.64],
                    left=["3"] + gap(2) + ["4"] + gap(4) + ["5"] + gap(12) + ["6"], bottom=["7", "13"], bottom_x=[-5.08, 5.08])
A["TPS56A37"] = dict(w=30.48, left=["8"] + gap(6) + ["1"] + gap(5) + ["10"] + gap(5) + ["5"], right=["7"] + gap(4) + ["6"] + gap(6) + ["2"] + gap(5) + ["4"],
                     bottom=["3", "9"])
A["TPS62933P"] = dict(w=30.48, left=["3"] + gap(6) + ["2"] + gap(5) + ["1"], right=["6"] + gap(4) + ["5"] + gap(6) + ["8"] + gap(5) + ["7"], bottom=["4"])
A["TPS2553"] = dict(w=20.32, left=["1"] + gap(6) + ["3"], right=["6"] + gap(4) + ["4"], bottom=["2", "5"], bottom_x=[-5.08, 5.08])
A["TCA6416A"] = dict(w=30.48, left=["19", "20"] + gap(2) + ["24"] + gap(2) + ["18"] + gap(2) + ["22"], right=[str(k) for k in range(1, 9)] + [N] + [str(k) for k in range(10, 18)],
                     top=["23", "21"], bottom=["9", "25"])
A["TCA9539"] = dict(w=30.48, left=["22", "23"] + gap(2) + ["3"] + gap(2) + ["21", "2"] + gap(2) + ["1"],
                    right=[str(k) for k in range(4, 12)] + [N] + [str(k) for k in range(13, 21)], top=["24"], bottom=["12"])
A["74HC4067"] = dict(w=30.48, left=[str(k) for k in range(9, 1, -1)] + [str(k) for k in range(23, 15, -1)], right=["1"] + gap(8) + ["10", "11", "14", "13"],
                     top=["24"], bottom=["15", "12"])
A["ADS131M08"] = dict(w=40.64, left=["29", "30", "32", "31", "1", "2", "4", "3", "5", "6", "8", "7", "9", "10", "12", "11"],
                      right=["23", "17", "19", "21", "20", N, "16", N, "18"] + gap(4) + ["22", "27"], top=["15", "26"], top_x=[-10.16, 10.16],
                      bottom=["13", "28", "25", "14", "24"], bottom_x=[-15.24, -12.7, -10.16, 0, 12.7])
A["SN74LV1T34"] = dict(w=12.7, left=["2"], right=["4", N, "1"], top=["5"], bottom=["3"])
A["SN74AHCT1G125"] = dict(w=12.7, left=["2"], right=["4"], top=["5"], bottom=["1", "3"])
A["GAQY212GS"] = dict(w=15.24, left=["1", N, "2"], right=["3", N, "4"])
A["RP2354A"] = dict(w=71.12, left=gap(4) + ["52", "51"] + gap(3) + ["21"] + gap(3) + ["22"] + gap(5) + ["26"] + gap(3) + ["60"] + gap(3) + ["24", "25"] + gap(3) + ["48"] + gap(3) + ["50", "6", "23", "39"],
                    right=[str(k) for k in GP], top=["1", "11", "20", "30", "38", "45", "44", "53", "54", "49", "46"],
                    top_x=[-27.94 + 2.54 * k for k in range(10)] + [20.32], bottom=["61", "47"], hide="nc")
