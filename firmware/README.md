# Prebuilt FPGA firmware / Готовая прошивка

[Download ZIP / Скачать ZIP](./FPGA_Bacteria_Host_v1_7_4_BRAM.zip)

| Field / Поле | Value / Значение |
|---|---|
| FPGA firmware / Прошивка | v1.7.4 BRAM |
| Desktop app / Программа | v1.7.5 / v1.8.0 |
| Target / Плата | Tang Nano 20K, GW2AR-18C-QFN88 |
| Part / Микросхема | GW2AR-LV18QN88C8/I7 |
| Tool version in header / Версия Gowin в заголовке | V1.9.12.04-1 (89079) |
| Header checksum / CheckSum из заголовка | 0xA0D7 |
| Extracted file size / Размер .fs | 7262000 bytes |

SHA-256 of extracted `FPGA_Bacteria_Host_v1_7_4_BRAM.fs`:

```text
a97b8eaa3e8b354dfe74b2016b52f487618c005b5f38fded90dc9aa7815ba529
```

Extract the ZIP, select the matching Tang Nano 20K in Gowin Programmer, and load the `.fs` into SRAM for testing. If v1.7.4 BRAM is already running, no reprogramming is needed for app v1.7.5 or v1.8.0. This file was supplied by the project owner, with all original Gowin header notices preserved. The file header and ZIP integrity were verified; the exact file has not been independently built or physically tested here. Refer to the source project and timing reports when building your own firmware. The MIT license covers the project's original source and documentation, not third-party vendor tools or notices.

Распакуйте ZIP, выберите соответствующую плату Tang Nano 20K в Gowin Programmer и загрузите `.fs` в SRAM для проверки. Если v1.7.4 BRAM уже работает, перепрошивка для программы v1.7.5 или v1.8.0 не нужна. Файл предоставлен автором проекта; оригинальный заголовок Gowin сохранён. Проверены заголовок и целостность ZIP, но именно этот файл независимо не собирался и не проверялся на физической плате. При самостоятельной сборке проверяйте отчёты по ресурсам и таймингам. MIT относится к оригинальным исходникам и документации проекта, не к инструментам производителя и их уведомлениям.
