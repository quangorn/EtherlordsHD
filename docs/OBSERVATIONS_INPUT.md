# Наблюдения: ввод, hotkey, хуки

Проблема: в каноне (borderless 3840×2160, `FullScreen=0`) `Alt+Tab` и `Win`
не работают. Документ фиксирует, что проверено статически (файл exe) и что
измерено запусками. Факты помечены **[замер]**, выводы — **[вывод]**,
неизвестное — **[?]**.

## Хуки в `Etherlords.exe`

- **[замер]** Из USER32 игра импортирует `SetWindowsHookExA` (IAT-слот
  `0x75633c`), `CallNextHookEx` (`0x756348`), `UnhookWindowsHookEx`
  (`0x756368`), `GetForegroundWindow` (`0x75649c`), `SetForegroundWindow`
  (`0x7564b4`), `GetKeyState` (`0x75634c`), `GetAsyncKeyState` (`0x756458`).
  `etherlords.dll` не импортирует ни одного хук-API ( KERNEL32, USER32,
  ADVAPI32 — 3 модуля, хуков нет).
- **[замер]** `SetWindowsHookExA` вызывается ровно в двух местах (поиск по
  IAT-слоту, `tools/exe/pe.py --refs-for 0x75633c`):

  | место (VA) | смещение в файле | idHook | lpfn | hMod | поток | функция |
  |---|---|---|---|---|---|---|
  | `0x6fd96e` | `0x2fd96e` | `-1` = `WH_MSGFILTER` | `0x6fde12` | `0` | из `GetCurrentThreadId` (`0x7561ec`) | `FUN_006fd94b` |
  | `0x6ff59d` | `0x2ff59d` | `5` = `WH_SYSMSGFILTER` | `0x6ff375` | `0` | из `GetCurrentThreadId` | `FUN_006ff56b` |

- **[вывод]** Оба хука ставятся с `hMod = NULL` и текущим потоком, то есть оба
  локальны для потока игры: они не могут фильтровать системные hotkey
  (`Alt+Tab`, `Win`) — глобальный хук требует `hMod` с DLL и `dwThreadId = 0`.
- **[замер]** Процедура `WH_MSGFILTER` (`0x6fde12`, Ghidra относит адрес к
  телу `FUN_006fdd15`, отдельной процедуры нет) по байтам:
  `push esi; call 0x7037ca; cmp byte [eax+0x14],0;` — если флаг состояния MFC
  выставлен, сразу `CallNextHookEx`. При `nCode >= 0` вызывается `0x6fd870`
  = `AfxGetThread`; если поток получен, делается виртуальный вызов
  `[pThread+0x70]` (`CWinThread::OnMessageFilter`) и его результат
  возвращается как значение хука (сообщение проглатывается), иначе
  `CallNextHookEx`.
- **[замер]** Процедура `WH_SYSMSGFILTER` (`FUN_006ff375`): при `nCode != 3`
  сразу `CallNextHookEx`; при `nCode == 3` работает MFC-механизм подмены
  оконной процедуры (`GetWindowLongA(-4)`, свойство `AfxOldWndProc423`,
  `GlobalAddAtomA("AfxOldWndProc423")`, `SetWindowLongA(-4, FUN_006ff2f9|
  FUN_006ff19a)`), затем `CallNextHookEx` и снятие хука при флаге состояния.
- **[вывод]** Оба хука — машинерий MFC (`AfxGetThread`, атом
  `AfxOldWndProc423`), а не игровая защита от Alt+Tab.
- **[замер]** Путь неудачной установки хука `FUN_006fb0d6` бросает C++
  исключение (`__CxxThrowException`), поэтому «сделать вызов возвращающим 0»
  небезопасно: MFC уйдёт в исключение.
- **[замер]** Все три места снятие хука (`0x6ff55a`, `0x6ff5de`, `0x703562`)
  результат `UnhookWindowsHookEx` не используют; фиктивный ненулевой
  `HHOOK` безопасен (вызов вернёт FALSE, поле обнуляется).

## Что измерялось про Alt+Tab и Win

- **[замер]** В каноне, игра в foreground: `Alt+Tab`, `Win`, `Alt+Space`
  (физические `keybd_event`) ничего не делают — foreground остаётся окном
  игры, окно переключателя (`#32768`) не появляется ни на одном шаге. Окно:
  `style=0x94080000`, `ex=0`, `3840×2160` в `0,0`. Скрипт
  `cache/game_alttab.ps1`.
- **[замер]** Контроль, окно собственного процесса (`scratch/fux.c`): тот же
  тип окна — `WS_POPUP|WS_VISIBLE|WS_CLIPSIBLINGS` (`style=0x94000000`,
  `ex=0`), размер ровно `3840×2160` в `0,0`. `Alt+Tab` переключает foreground,
  `Win` меняет foreground. То есть «full-screen state → подавление hotkey» на
  этой машине (Windows 10, 10.0.19045.6456) не включается для borderless-окна.
- **[замер]** Game Bar Presence Writer (`GameBarPresenceWriter`) во время игры
  не запущен: механизм подавления через Game Bar на этой машине отсутствует.
  Скрипт `cache/game_alttab2.ps1`.
- **[замер]** Патч, снимающий оба хука (реестр `no-msgfilter-hook`), применён
  к копии установки в `scratch/ell_test` и запущен: `Alt+Tab` продолжил не
  работать. Копия ставит хуки? нет — вызовы нейтрализованы; хук не ставится.
  **[?]** Кавиат: у копии окно измерено как `6720×3780` (DPI-виртуализация:
  для копируемого пути exe нет персональных DPI-флагов установки), geometry
  отличается от канона, поэтому запуск не сравним напрямую. Замер нужно
  повторить при одинаковой геометрии окна.
- **[замер]** Монитор глобального `WH_KEYBOARD_LL` (`scratch/keymon.c`,
  ставится после запуска игры, по LIFO вызывается первым). Прогон с маркерами
  фаз (`cache/keydelivery.ps1`, `F1` = vk 112 перед каждой фазой):

  | фаза | `Tab` (vk 9) в логе | `Alt` (vk 164) | `Win` (vk 91) |
  |---|---|---|---|
  |control (окно собственного процесса, borderless 3840×2160)| есть (down/up) | есть | есть |
  |игра в foreground| **нет** | есть | — (не отправлялся) |
  |игра свёрнута| **нет** | есть | — |
  |игра закрыта| есть (down/up) | есть | — |

  То есть события `Tab` перестают поступать в системную цепочку ввода, пока
  процесс игры жив (и в foreground, и свёрнутый), и возвращаются после его
  выхода. События `Alt` при этом проходят. Значит подавление происходит ниже
  `WH_KEYBOARD_LL`, в стеке ввода Windows, и привязано к процессу игры.
- **[замер]** `SystemParametersInfoA` в exe вызывается один раз (`0x6e9e40`) с
  uAction `0x30` = `SPI_GETWORKAREA` (winuser.h) — read-only, к hotkey
  отношения не имеет. `SPI_SETSCREENSAVERRUNNING` = `0x61` в exe не встречается.
- **[замер]** В USER32-импортах exe нет ни `RegisterHotKey`, ни `BlockInput`,
  ни raw-input API: hotkey игра не регистрирует и ввод не блокирует
  штатными средствами.

## Кандидаты на подавление и что по ним проверено

- **[замер]** `DirectInput` игра не использует: в импортах exe нет ни
  `dinput8.dll`, ни `dinput.dll` (полный список импортов exe —
  `WSOCK32, DSOUND, DDRAW, WINMM, mss32, binkw32, KERNEL32, USER32, GDI32,
  comdlg32, WINSPOOL, ADVAPI32, COMCTL32, ole32, OLEAUT32`). Значит
  «эксклюзивный клавиатурный захват DirectInput» — не механизм игры.
- **[замер]** Из DDRAW exe импортирует только `DirectDrawCreateEx` и
  `DirectDrawEnumerateExA`; вызовы Surface-методов идут через vtable
  (`call [eax+0x24]` и т. п.), явных вызовов `SetCooperativeLevel` с
  константой уровня в коде не найдено (поиск по формам обращений к vtable).
- **[замер]** Файлы `2DintMMX.dll` и `3DfpFPU.dll` в установке (это файлы
  игры, не dgVoodoo) импортируют `SetWindowsHookExA`, `CallNextHookEx`,
  `UnhookWindowsHookEx`, `GetKeyState`, `SetFocus`, `GetFocus`. Тот же
  MFC-машинерий, что и в exe; глобальных (с `hMod`) хуков нигде не найдено.
- **[замер]** `DDraw.dll` (dgVoodoo 2.87.6, x86, 256 000 байт, sha256
  `f68cd82b…bef`) — упакованный загрузчик: 3 секции, первая без
  file-байт, импортов всего 8 (`LoadLibraryA`, `GetProcAddress`,
  `VirtualProtect`, `BitBlt`, `GetDCEx`, `CoTaskMemFree`,
  `SHGetFolderPathW`, SHLWAPI ord158). Статически прочитать его хук-API и
  input-API нельзя; что dgVoodoo делает с клавиатурой — только замер.
- **[замер]** Эксперимент «игра без dgVoodoo» (`scratch/ell_test` без
  `DDraw.dll`, `D3DImm.dll`, `dgVoodoo.conf`, системный
  `C:/Windows/System32/ddraw.dll`) не состоялся: игра стартует и показывает
  ошибку
  `Can't create HW IDirect3DDevice# interface (w/ or w/o T&L). (0x88760082)
  DirectDraw received a pointer that was an invalid DIRECTDRAW object`,
  то есть Windows-ddraw для этой игры не годится и dgVoodoo обязателен.
  Изолировать «dgVoodoo vs игра» этим способом нельзя.

## Открытые вопросы

- **[?]** Механизм подавления: события `Tab` исчезают ниже `WH_KEYBOARD_LL`,
  привязаны к процессу игры, процесс живёт — подавление живёт. Кандидаты:
  состояние fullscreen процесса в win32k (legacy DirectDraw/DXGI «fullscreen
  state»), код упакованного dgVoodoo-DDraw, или что-то ещё. Статических
  признаков клавиатурного хука в exe нет, DirectInput не используется.
- **[?]** Есть ли у процесса игры флаг fullscreen-state: его нельзя прочитать
  извне штатным API (`GetFullscreenUserPreference` в user32 этой машины
  отсутствует). Косвенная проверка — запуск той же игры с другим конфигом
  dgVoodoo и сравнение лога keymon.
- **[?]** Доходят ли события `Tab`/`Alt` до очереди сообщений окна игры
  (`WM_KEYDOWN`) — отдельный замер, ещё не делался.
- **[?]** Влияние `CaptureMouse=true` (dgVoodoo) на клавиатурный поток:
  перебор `CaptureMouse=false`, `WindowedAttributes` без `fullscreensize`,
  `AppControlledScreenMode=true`, с ключом-замером keymon.
- **[?]** Повторить патч-замер при канонической геометрии окна (3840×2160):
  копия в `scratch/ell_test` без DPI-флагов установки даёт окно `6720×3780`,
  и запуск на копии не сравним с каноном напрямую.

## Инструменты и скрипты этого раздела

- `tools/exe/pe.py` — read-only PE-парсер: секции, RVA↔offset, импортные
  таблицы, поиск адресных ссылок (`FF 15 <slot>` и другие формы).
  `python3 tools/exe/pe.py <file> --find-import USER32.dll SetWindowsHookExA`,
  `--refs-for 0x75633c`.
- `tools/exe/patch.py` — реестр anchor-патчей: `--list`, `--check`,
  `--apply --target --out`, `--restore`. Реестр: `patches/exe/*.toml`.
- `patches/exe/no-msgfilter-hook.toml` — снимает оба вызова
  `SetWindowsHookExA` (см. `docs/PATCHES.md`).
- `cache/game_alttab.ps1`, `cache/game_alttab2.ps1`, `cache/keydelivery.ps1`,
  `scratch/fux.c`, `scratch/keymon.c` — замеры.
