# Languages / Языки

Russian (default) and English are supported. Choose the language in the main window toolbar, disconnecting from the FPGA first. A running hardware world is autonomous after disconnection. The desktop app restarts to reinitialize all translated labels and guides consistently. Settings not sent to the board and open windows are not retained. The selection is stored in the user's home directory (`.fpga_bacteria_lab/language.json`); the environment variable `FPGA_BACTERIA_LANG` overrides the selection for the process. Native system file chooser UI follows OS settings.

Русский язык выбран по умолчанию. Выберите `English` или `Русский` в верхней панели. Остановите запись/серию, отключите плату в программе и подтвердите перезапуск; уже запущенный мир работает автономно. Несохранённые настройки редактора и открытые окна закрываются. Язык сохраняется.

## Adding another locale / Третий язык

`pc/i18n.py` loads a JSON catalog from `pc/locales/`. Russian source strings inside `tr()` serve as translation keys. `en.json` contains English translations. To add Simplified Chinese (`zh-Hans`), copy the catalog, translate only values while keeping the numbered format placeholders and significant whitespace, then add a locale entry to `LANGUAGES`. Review long text, canvas diagrams, CJK glyph rendering and native Windows/macOS fonts before release. CSV column names, data, UART commands and FPGA RTL must remain unchanged.

Run the 5 locale tests with `FPGA_BACTERIA_LANG=ru` and all regression tests before release.

## Visual test checklist

- Both languages: buttons, presets, rule checkboxes, settings, diagnostics, Research, Genes and Evolution, charts and genealogy.
- Open CSV offline and select bacteria; check chart/guide text and controls for clipping.
- Language switch must refuse while a connection, recording or batch is active. Disconnect and switch; restart should retain selected language.
- Reconnect to an already-running FPGA without preparing/resetting it.
- Collect screenshots after testing; include only public-safe content (no personal serial IDs, filenames or unrelated desktop information).
