# Examples / Примеры

These files contain simulated data, **not physical board recordings**. / Здесь данные симуляции, **не записи с физической платы**.

## Offline replay / Просмотр CSV

- `rtl_kinship.csv`: two snapshots (step 0 and 200) extracted from the included Verilator UART fixture tests/rules_packets.bin, frames 6 and 7 (zero-based). The configuration is hunting mode 3, poison mode 2. Initial population 16, final population 12. Timestamps are assigned as step / 10 for this example and are not measured timings; the large interval does not reconstruct missing steps.
- `../tests/demo_replay.csv`: older v1.6.3 software-reference replay with 31 sampled frames. It is included to demonstrate reading older logs.

Откройте программу → «Просмотр CSV…» → «Открыть CSV…». Загрузите один из файлов. В отличие от полноценной записи, rtl_kinship.csv состоит только из двух состояний. На шаге 200 откройте «Эволюция…» или выберите живую бактерию, чтобы увидеть её линию.

Reproduce / Воспроизвести:

```sh
python examples/generate_examples.py
python tests/check_csv.py examples/rtl_kinship.csv
```
