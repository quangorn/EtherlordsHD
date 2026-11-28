# Состояние проекта

Обновляется каждым коммитом, меняющим состояние. Факты помечены источником:
**[замер]** — получено чтением файлов игры/системы, **[план]** — решение,
**[?]** — открытый вопрос.

## Фазы

| Фаза | Статус |
|------|--------|
| 0. Скелет репо, конфиг, пути, манифест md5, checker | сделан: манифест 171 файл, `check_state.py` (core/full), `docs/VERIFY.md` |
| Обвязка dgVoodoo2 (borderless, 4K/1440p/1080p) | 4K: готово (окно во весь экран, режим монитора не меняется); 1440p/1080p — только в окне, там нужен HD-скейлер UI |
| 1. Форматы `.res`/`MMP`/`.tsr` | не начата |
| 2. Замеры UI по разрешениям | не начата |
| 3. RE движка и выбор внедрения | не начата |
| 4. Масштабирование UI | не начата |
| 5. HD-ассеты | не начата |
| 6. Релиз | не начата |

## Установка игры

- **[замер]** Корень: `game.install_dir` (GOG, id `1207659112`), русская
  локализация (тексты UTF-16 в `Resources/text.res`), версия 1.07.
- **[замер]** 195 файлов, 1 475 115 827 байт (без `_win11_fix_backup_*`
  и `__support/`) — замер до восстановления из архива.
- **[замер]** После восстановления из `original.7z` (28.11) установка снова
  чистая: 168 файлов, из них 3 ролика (`Resources/Movies/fishtank.bik`,
  `intro.bik`, `nival.bik`) удалены пользователем. Обвязки нет:
  `DDraw.dll`, `D3DImm.dll`, `dsound.dll`, `dgVoodoo.conf` в установке
  отсутствуют.
- **[план]** IndirectSound и single-core launcher **не используем**: на Windows 10
  игра работает без них.
- **[план]** dgVoodoo2 ставим сами, версия 2.87.6 (последняя на 28.11.2026);
  канон — native resolution, borderless, без смены режима монитора при Alt-Tab.
- **[замер]** Обвязка поставлена: `DDraw.dll` и `D3DImm.dll` 2.8.7.6,
  канон `patches/config/dgVoodoo.conf` (оконный borderless), `settings.ini`:
  `VideoResolution=3840x2160`, `FullScreen=0`. Окно — `3840x2160` в `0,0`
  без рамки, режим монитора не меняется при старте, сворачивании и выходе.
  Детали — `docs/OBSERVATIONS_ENGINE.md`.
- **[замер]** Меню и credits рисуются фиксированно в 1024×768 в левом верхнем
  углу поверхности; при разрешении ниже рабочего стола изображение остаётся
  1:1 в углу (dgVoodoo не масштабирует содержимое окна). Практический вывод:
  до HD-скейлера UI играбельно только разрешение = рабочему столу.
- **[замер]** Текущий `settings.ini`: `VideoResolution=3840x2160`, `FullScreen=0`,
  `UseSWCursors=1`, `Locale=!Japan`.
- **[замер]** Монитор: 3840×2160, системный масштаб 175 % (логически 2194×1234).

## Бэкап и сторонний фикс

- **[замер]** `D:/For Games/Etherlords/original.7z` — 721 155 783 байт,
  171 файл / 12 каталогов, 1 463 513 398 байт распакованных. Чистый GOG-набор:
  ни `DDraw.dll`, ни `D3DImm.dll`, ни `dsound.dll`, ни `dgVoodoo.conf`
  в архиве нет; `settings.ini` — 1471 байт.
- **[замер]** Сторонний `Etherlords_Win11_Fix_v4_friendly_flat.zip` (9.8 МБ,
  автор zik_sc): `files/` = `DDraw.dll`, `D3DImm.dll`, `dgVoodoo.conf`,
  `dsound.dll`, `dsound.ini` (dgVoodoo 2.87.1, IndirectSound 0.20);
  `docs/` — исходные архивы этих сборок и лицензия IndirectSound;
  установщик PowerShell с бэкапом `_win11_fix_backup_YYYYMMDD_HHMMSS`,
  безопасный режим без голосов, деинсталлер.
- **[замер]** Установщик фикса правит `settings.ini`: `VideoResolution=1024x768`,
  `FullScreen=1`, `VideoColorDepthInBits=32`, `AudioStreaming=0`,
  `PlayAmbientSounds=0`, `TextureQuality=0`, `UseSWCursors=1` и т. п.
- **[замер]** Их `dgVoodoo.conf`: `OutputAPI=d3d11_fl10_0`, `FullScreenMode=true`,
  `ScalingMode=stretched_4_3`, `FullscreenAttributes=fake`, `FPSLimit=60`,
  `Resolution=unforced`, `ImageScaleFactor=1`. Схема — рендер 1024×768 и
  растяжение на весь экран.
- **[замер]** В установке на момент разведки конфиг был другой: `FullScreenMode=false`,
  `ScalingMode=stretched_4_3`, `FullScreen=0`, `VideoResolution=3840x2160`.
  После восстановления из архива конфига в игре нет вовсе.
- **[план]** Фикс не используем. dgVoodoo2 берём как транспорт и обновляем до
  последней версии; наш канон — native resolution, borderless, AR сохраняется,
  IndirectSound и single-core launcher остаются.

## Бинарники

- **[замер]** `Etherlords.exe` — 4 313 088 байт, PE32 (i386), MSVC6/MFC,
  timestamp 2002-07, секции `.text/.rdata/.data/SGI_STL_ /.rsrc`, символов нет.
- **[замер]** `etherlords.dll` — 5 409 836 байт, PE32, экспорт 75 байт таблицы
  (не разобран), `.data` 2.4 МБ — игровая часть.
- **[замер]** Импорт exe: `WSOCK32, DSOUND, DDRAW, WINMM, mss32, binkw32, KERNEL32,
  USER32, GDI32, comdlg32, WINSPOOL, ADVAPI32, COMCTL32, ole32, OLEAUT32`.
  Из DDRAW — только `DirectDrawCreateEx`, `DirectDrawEnumerateExA`;
  D3D8/D3D9 не используются.
- **[замер]** DPI-манифеста/`<assembly>` в exe нет.
- **[замер]** GDI используется для 2D-текста: `CreateFontA`, `ExtTextOutA`,
  `TextOutA`, `GetTextExtentPoint32A`, `SetMapMode`, `SetViewportExtEx`,
  `ScaleViewportExtEx`, `CreatePalette`, `SelectPalette`.

## Ввод: Alt+Tab и Win-клавиша

- **[решено 28.11.2026]** Причина — GOG-овская база совместимости
  `GOG.com Etherlords` (шим `IgnoreAltTab`): `AcGenral.DLL` в процессе игры
  ставит глобальный `WH_KEYBOARD_LL`-хук, который съедает `Alt+Tab`, `Win`,
  `Ctrl+Esc`, `Alt+Esc`. Снятие базы возвращает hotkey, канон borderless не
  меняется. Инструмент — `tools/install/compat_ignorealttab.py`
  (`--status` / `--uninstall` / `--restore`), эталон базы —
  `patches/compat/GOG-Etherlords-IgnoreAltTab.sdb`.
- **[замер]** До снятия: `Alt+Tab`, `Win`, `Alt+Space` не работали
  (`Ctrl+Esc`, `Alt+Esc` — тоже), `Alt+F4` работал; foreground оставался
  окном игры, окно переключателя не появлялось (`cache/game_alttab.ps1`).
- **[замер]** Окно собственного процесса того же стиля и геометрии
  (`WS_POPUP|WS_VISIBLE|WS_CLIPSIBLINGS`, `ex=0`, `3840×2160` в `0,0`,
  `scratch/fux.c`) hotkey не глушит: Alt+Tab переключает foreground, Win
  работает. На этой машине (Windows 10, 10.0.19045.6456) borderless-окно
  само по себе подавления не даёт.
- **[замер]** Game Bar Presence Writer во время игры не запущен — механизм
  Game Bar на этой машине отсутствует (`cache/game_alttab2.ps1`).
- **[замер]** Монитор глобального `WH_KEYBOARD_LL` (`scratch/keymon.c`):
  события `Tab` пропадают из системной цепочки ввода, пока процесс игры жив
  (foreground и свёрнутый), и возвращаются после выхода игры; `Alt` проходит
  (`cache/keydelivery.ps1`).
- **[замер]** Механизм хука шима: прокси-DDraw логирует
  `SetWindowsHookEx(idHook=13, hMod=AcGenral.DLL, tid=0)` из процесса игры
  (`cache/evidence/alttab_acgenral_hook.log`). Приостановка всех потоков игры
  (`SuspendThread`) сразу возвращала `Alt+Tab`, после `ResumeThread` — снова
  нет.
- **[замер]** После снятия базы на канонической установке (`game.install_dir`):
  `Alt+Tab`
  уводит фокус и возвращает, игра отвечает, `Win` открывает «Пуск»,
  `Ctrl+Esc`/`Alt+Esc` работают, режим монитора не меняется, окно
  `3840×2160` borderless (`tools/measure/alttab_ok.ps1`).
- **[?]** Новая установка GOG или её обновление снова поставит базу: держать
  `--status` в регрессе (`docs/VERIFY.md`).
- **[замер]** Хуки exe — машинерий MFC: `WH_MSGFILTER` (процедура `0x6fde12`,
  установка `0x6fd96e`) и `WH_SYSMSGFILTER` (`0x6ff375`, установка
  `0x6ff59d`), оба с `hMod = 0` и текущим потоком, то есть только для потока
  игры. DirectInput игра не использует. Патч, снимающий оба вызова
  (`no-msgfilter-hook`), на копии Alt+Tab не вернул.
- **[снято]** Замер влияния dgVoodoo на ввод (`CaptureMouse`,
  `WindowedAttributes`, `AppControlledScreenMode`) не нужен: подавление hotkey
  к dgVoodoo не относится (проверено `DisableAltEnterToToggleScreenMode`,
  `WindowedAttributes=borderless,fullscreensize` и `borderless` — поведение
  одинаковое, причина была в базе совместимости).
  Подробности — `docs/OBSERVATIONS_INPUT.md`, опровергнутые гипотезы —
  `docs/CONTRADICTIONS.md`.

## Ассеты

- **[замер]** Контейнер `.res`: `u32 magic = 0x019CE23C`, `u32 count`,
  `u32 dataSize`, `u32 namesSize`; данные не сжаты; имена — конкатенация без
  нулевых разделителей в хвосте файла; индекс записей лежит между данными и
  блоком имён (структура записи требует уточнения на фазе 1).
- **[замер]** Размеры/число записей: `textures.res` 337 695 148 / 1433,
  `figures.res` 245 496 366 / 907, `crfigures.res` 239 404 258 / 150,
  `pfx.res` 238 572 926 / 672, `sfx.res` 161 343 619 / 2776,
  `gp1tex.res` 3 575 598 / 28, `regs.res` 1 865 601 / 33,
  `fx.res` 724 485 / 97, `camera.res` 89 386 / 53, `animdb.res` 146 397 / 40,
  `MEPicture.res` 103 560 / 47, `materials.res` 870 / 8, `text.res` 413 648 / 1.
- **[замер]** Текстуры — формат `MMP`: заголовок `MMP\0`, ширина/высота,
  поля в стиле `DDPIXELFORMAT`; первая запись — RGB555
  (`0x7C00/0x3E0/0x1F`), мип-цепочки.
- **[замер]** Категории `textures.res`: Interface 603, Creatures 250,
  TerrainObjects 198, Heroes 156, Effects 79, CombatScenes 68, Cursors 30
  (+ `Cursors.bak` 27), EffectsObjects 20, RoadsCreeks 2.
- **[замер]** Карта: `tileset.tsr` (1 575 952 байт, тайлы 128×128),
  миссии `maps/*.map` (37 файлов).
- **[замер]** Ролики — отдельные файлы `Resources/Movies/*.bik`: 27 штук,
  168 559 372 байт (`intro.bik` 35 МБ, `nival.bik` 4.7 МБ,
  `outtro1..4.bik` по 25 МБ). Загрузка меню из-за intro — кандидат на модуль
  skip-intro.
- **[замер]** Звук: 22 mp3 (39.5 МБ) в `Resources/Music`, эффекты в `sfx.res`,
  `mss32.dll` + `MP3DEC.ASI`.

## Открытые вопросы

- **[снято]** Механизм подавления `Alt+Tab`/`Win` — база совместимости GOG
  (`IgnoreAltTab` → глобальный `WH_KEYBOARD_LL` из `AcGenral.DLL`), см. раздел
  «Ввод: Alt+Tab и Win-клавиша».
- **[?]** Внедрение кода: прокси-DLL поверх dgVoodoo, патч таблицы импорта exe
  или комбинация — решается по результатам фазы 3.
- **[?]** Поддерживает ли `MMP`/движок 32-битные поверхности с альфой
  (нужно для HD-ассетов и качества UI).
- **[?]** Закон масштабирования UI: что рисуется DDraw-блитами, что GDI/MFC
  (фаза 2).
- **[?]** Как движок выбирает разрешение и режим окна при старте (фаза 3).
