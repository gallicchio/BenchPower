| pin | data sheet (Fig. 2) | symbol | U300 net | U350 / U400 net | the guide and data sheet want | verdict |
|---:|---|---|---|---|---|---|
| 1 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 2 | GPIO0 | GPIO0 | I2CA_SDA | open | see the table of GPIOs | ok |
| 3 | GPIO1 | GPIO1 | I2CA_SCL | open | see the table of GPIOs | ok |
| 4 | GPIO2 | GPIO2 | I2CB_SDA | open | see the table of GPIOs | ok |
| 5 | GPIO3 | GPIO3 | I2CB_SCL | open | see the table of GPIOs | ok |
| 6 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 7 | GPIO4 | GPIO4 | QW1_SDA_M | PRB1_TX / PRB2_TX | see the table of GPIOs | ok |
| 8 | GPIO5 | GPIO5 | QW1_SCL_M | PRB1_RX / PRB2_RX | see the table of GPIOs | ok |
| 9 | GPIO6 | GPIO6 | QW2_SDA_M | open | see the table of GPIOs | ok |
| 10 | GPIO7 | GPIO7 | QW2_SCL_M | open | see the table of GPIOs | ok |
| 11 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 12 | GPIO8 | GPIO8 | ADC_MISO | open | see the table of GPIOs | ok |
| 13 | GPIO9 | GPIO9 | ADC_CS1_N | open | see the table of GPIOs | ok |
| 14 | GPIO10 | GPIO10 | ADC_SCK | open | see the table of GPIOs | ok |
| 15 | GPIO11 | GPIO11 | ADC_MOSI | open | see the table of GPIOs | ok |
| 16 | GPIO12 | GPIO12 | ADC_CS2_N | PRB1_SWCLK / PRB2_SWCLK | see the table of GPIOs | ok |
| 17 | GPIO13 | GPIO13 | ADC_DRDY_N | PRB1_SWDI / PRB2_SWDI | see the table of GPIOs | ok |
| 18 | GPIO14 | GPIO14 | MUX_S0 | PRB1_SWDIO / PRB2_SWDIO | see the table of GPIOs | ok |
| 19 | GPIO15 | GPIO15 | MUX_S1 | open | see the table of GPIOs | ok |
| 20 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 21 | XIN | XIN | XI_M | XI_P1 / XI_P2 | crystal, 15 pF | ok |
| 22 | XOUT | XOUT | XO_M | XO_P1 / XO_P2 | 1 k, then crystal and 15 pF | ok |
| 23 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 24 | SWCLK | SWCLK | SWCLK_M | open | debug socket pin 1 (100 ohm) | ok |
| 25 | SWDIO | SWDIO | SWDIO_M | open | debug socket pin 3 (100 ohm) | ok |
| 26 | RUN | RUN | RUN_M | PRB1_RUN / PRB2_RUN | pulled up inside; a switch to ground | ok |
| 27 | GPIO16 | GPIO16 | MUX_S2 | open | see the table of GPIOs | ok |
| 28 | GPIO17 | GPIO17 | MUX_S3 | open | see the table of GPIOs | ok |
| 29 | GPIO18 | GPIO18 | LED_DATA | open | see the table of GPIOs | ok |
| 30 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 31 | GPIO19 | GPIO19 | ALLOFF_N | open | see the table of GPIOs | ok |
| 32 | GPIO20 | GPIO20 | HOST_PRESENT | open | see the table of GPIOs | ok |
| 33 | GPIO21 | GPIO21 | ADC_MCLK | open | see the table of GPIOs | ok |
| 34 | GPIO22 | GPIO22 | PRB1_RUN | open | see the table of GPIOs | ok |
| 35 | GPIO23 | GPIO23 | PRB2_RUN | open | see the table of GPIOs | ok |
| 36 | GPIO24 | GPIO24 | PRB_BOOT_N | open | see the table of GPIOs | ok |
| 37 | GPIO25 | GPIO25 | ADC_SYNC_N | open | see the table of GPIOs | ok |
| 38 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 39 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 40 | GPIO26_ADC0 | GPIO26 | MUX1_OUT | open | see the table of GPIOs | ok |
| 41 | GPIO27_ADC1 | GPIO27 | MUX2_OUT | open | see the table of GPIOs | ok |
| 42 | GPIO28_ADC2 | GPIO28 | DBG_TX | open | see the table of GPIOs | ok |
| 43 | GPIO29_ADC3 | GPIO29 | DBG_RX | open | see the table of GPIOs | ok |
| 44 | ADC_AVDD | ADC_AVDD | 3V3 | 3V3 | 3.3 V, 100 nF | ok |
| 45 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 46 | VREG_AVDD | VREG_AVDD | AV_M | AV_P1 / AV_P2 | 3.3 V through 33 ohm, 4.7 uF to ground | ok |
| 47 | VREG_PGND | VREG_PGND | GND | GND | ground | ok |
| 48 | VREG_LX | VREG_LX | LX_M | LX_P1 / LX_P2 | 3.3 uH to 1.1 V | ok |
| 49 | VREG_VIN | VREG_VIN | 3V3 | 3V3 | 3.3 V, 4.7 uF at the pin | ok |
| 50 | VREG_FB | VREG_FB | 1V1_M | 1V1_P1 / 1V1_P2 | the 1.1 V at the output capacitor | ok |
| 51 | USB_DM | USB_DM | M_UDM | P1_UDM / P2_UDM | 27 ohm in series | ok |
| 52 | USB_DP | USB_DP | M_UDP | P1_UDP / P2_UDP | 27 ohm in series | ok |
| 53 | USB_OTP_VDD | USB_OTP_VDD | 3V3 | 3V3 | 3.3 V (3.135 V at least), 100 nF | ok |
| 54 | QSPI_IOVDD | QSPI_IOVDD | 3V3 | 3V3 | 3.3 V (RP2354: 2.97 V at least), 100 nF | ok |
| 55 | QSPI_SD3 | QSPI_SD3 | open | open | open (flash inside) | ok |
| 56 | QSPI_SCLK | QSPI_SCLK | open | open | open (flash inside) | ok |
| 57 | QSPI_SD0 | QSPI_SD0 | open | open | open (flash inside) | ok |
| 58 | QSPI_SD2 | QSPI_SD2 | open | open | open (flash inside) | ok |
| 59 | QSPI_SD1 | QSPI_SD1 | open | open | open (flash inside) | ok |
| 60 | QSPI_SS | QSPI_SS | SS_M | SS_P1 / SS_P2 | 1 k to the BOOTSEL switch; nothing else (flash inside) | ok |
| 61 | GND | GND | GND | GND | ground | ok |
