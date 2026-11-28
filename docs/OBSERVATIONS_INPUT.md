# Наблюдения: ввод, hotkey, хуки

Проблема: в каноне (borderless 3840×2160, `FullScreen=0`) `Alt+Tab` и `Win`
не работают. Документ фиксирует, что проверено статически (файл exe) и что
измерено запусками. Факты помечены **[замер]**, выводы — **[вывод]**,
неизвестное — **[?]**.

**Итог (28.11.2026, решено):** hotkey глушит не игра и не dgVoodoo, а
GOG-овская **база совместимости** `GOG.com Etherlords` с шимом `IgnoreAltTab`:
`AcGenral.DLL`, загруженный в процесс игры, ставит глобальный
`WH_KEYBOARD_LL`-хук. Снятие базы возвращает `Alt+Tab`, `Win`, `Ctrl+Esc`,
`Alt+Esc`; канон borderless при этом не меняется. Инструмент —
`tools/install/compat_ignorealttab.py`, см. раздел «Причина: база
совместимости GOG» ниже и `docs/PATCHES.md` (`compat-ignorealttab`).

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

## Причина: база совместимости GOG (`IgnoreAltTab`)

- **[замер]** В `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\InstalledSDB`
  зарегистрирована база `GOG.com Etherlords` (GUID `{c0fe3678-3a45-40bf-94f8-37e8877e5fe0}`,
  файл `C:/Windows/AppPatch/CustomSDB/{c0fe3678-…}.sdb`, 572 байта, ставится
  установщиком GOG). Строки внутри SDB: `GOG.com Etherlords`, `Etherlords.exe`,
  `Etherlords`, `GOG.com`, **`IgnoreAltTab`**. Копия файла в git:
  `patches/compat/GOG-Etherlords-IgnoreAltTab.sdb` (sha256
  `229624dc…5620ba`).
- **[замер]** Шим исполняет `AcGenral.DLL` (App Compatibility General shim):
  при старте игры он грузится в её процесс и вызывает
  `SetWindowsHookEx(WH_KEYBOARD_LL = 13, hMod = AcGenral.DLL, dwThreadId = 0)`,
  то есть ставит **глобальный** низкоуровневый хук клавиатуры. Лог прокси-DDraw
  (`cache/evidence/alttab_acgenral_hook.log`):

  ```
  user32!NtUserSetWindowsHookEx IAT slot: old=75CE1890 real=75CE1890
  SetWindowsHookEx(NtUser) idHook=13 lpfn=721028B0 hMod=720A0000(AcGenral.DLL) tid=0
    caller=USER32.dll+0x4104f
    -> hhook=017D080F err=0
  ```

  Хук ставится не кодом игры и не dgVoodoo, поэтому его и не было видно ни в
  импортах exe, ни в вызовах `SetWindowsHookExA` (MFC-хуки — отдельная,
  безобидная машинерия).
- **[вывод]** Глобальный LL-хук вызывается до обработки hotkey ядром, хук
  возвращает «съесть» → `Alt+Tab`/`Win`/`Ctrl+Esc`/`Alt+Esc` до оболочки не
  доходят. Этим объясняются все прежние замеры: `Tab` не доходит даже до
  `WH_KEYBOARD_LL`-монитора (он в цепочке позже), подавление живо, пока жив
  процесс, и работает для окна в бэкграунде и свёрнутого.
- **[замер]** Контроль механизма: приостановка всех потоков игры
  (`SuspendThread` × 59) → `Alt+Tab` сразу начинает работать, окно
  переключателя `MultitaskingViewFrame` появляется; после `ResumeThread` —
  снова нет. Это поведение хука, чей поток не отвечает
  (`LowLevelHooksTimeout`), а не состояние окна.
- **[замер]** Ложные следы, снятые по дороге: `SPI_GETSCREENSAVERRUNNING` = 0,
  `SPI_GETFASTTASKSWITCH` = 1, `SPI_SETSCREENSAVERRUNNING (0x61)` возвращает
  FALSE, приоритеты игры обычные (`NORMAL_PRIORITY_CLASS`, потоки 8),
  `ActivationContext`-процессов не появляется, `svchost`-сервисов не
  добавляется; игра не отбирает foreground обратно (проверено
  `SetForegroundWindow` на чужое окно — фокус остаётся).
- **[замер]** `Alt+Space` и `Alt+F4` работают и при активном шиме (их
  обрабатывает оконная процедура игры), `Alt+Tab`, `Win`, `Ctrl+Esc`,
  `Alt+Esc` — нет. Это совпадает с описанием шима `IgnoreAltTab`.
- **[замер]** Шим применяется **по имени файла**, а не по пути: копия игры в
  `scratch/ell_test` (другой exe-путь) тоже была подавлена, пока база стояла.
  Поэтому прежние замеры на копии были корректны в части hotkey (но не в
  части DPI-геометрии).
- **[замер]** После снятия базы на **канонической** установке
  (`game.install_dir`): `Alt+Tab` уводит фокус из игры, `Alt+Tab` обратно
  возвращает, игра отвечает (`WM_NULL` timeout 1 s), `Win` открывает меню
  «Пуск», `Ctrl+Esc`/`Alt+Esc` работают, режим монитора не меняется, окно
  остаётся borderless `3840×2160`. Замер — `tools/measure/alttab_ok.ps1`.
- **[вывод]** Никакой патч exe, hook-DLL или настройка dgVoodoo для этого не
  нужны: достаточно снять базу совместимости.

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
  выхода. События `Alt` при этом проходят. **[?]** Почему глобальный монитор,
  поставленный **позже** игры (и потому вызываемый по LIFO первым), тоже не
  видит `Tab` — не объяснено; вероятно, порядок вызовов LL-хуков разных
  разрядностей (keymon x64, игра x86) не следует LIFO. Сам факт подавления
  объясняется хуком шима (раздел «Причина: база совместимости GOG»).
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

- **[решено]** Механизм подавления — база совместимости GOG с шимом
  `IgnoreAltTab` (глобальный `WH_KEYBOARD_LL` из `AcGenral.DLL`), см. раздел
  «Причина: база совместимости GOG».
- **[?]** Порядок вызовов глобальных `WH_KEYBOARD_LL`-хуков разных разрядностей:
  x64-монитор, поставленный после x86-игры, `Tab` не видит. На решение не
  влияет, но мешает трактовать логи keymon как «полный поток ввода».
- **[?]** Доходят ли события `Tab`/`Alt` до очереди сообщений окна игры
  (`WM_KEYDOWN`) — отдельный замер, ещё не делался; после снятия базы вопрос
  стал неактуальным для задачи.
- **[?]** Установка GOG заново (или её обновление) вернёт базу совместимости:
  проверка состояния — `python3 tools/install/compat_ignorealttab.py --status`,
  это стоит включать в `check_state.py`/регресс позже.

## Инструменты и скрипты этого раздела

- `tools/exe/pe.py` — read-only PE-парсер: секции, RVA↔offset, импортные
  таблицы, поиск адресных ссылок (`FF 15 <slot>` и другие формы).
  `python3 tools/exe/pe.py <file> --find-import USER32.dll SetWindowsHookExA`,
  `--refs-for 0x75633c`.
- `tools/exe/patch.py` — реестр anchor-патчей: `--list`, `--check`,
  `--apply --target --out`, `--restore`. Реестр: `patches/exe/*.toml`.
- `patches/exe/no-msgfilter-hook.toml` — снимает оба вызова
  `SetWindowsHookExA` (см. `docs/PATCHES.md`).
- `tools/install/compat_ignorealttab.py` — состояние/снятие/возврат
  GOG-базы `IgnoreAltTab` (`--status` без админа, `--uninstall`/`--restore`
  с админом).
- `patches/compat/GOG-Etherlords-IgnoreAltTab.sdb` — эталонный файл базы
  (для `--restore`).
- `cache/evidence/alttab_acgenral_hook.log` — лог хука `WH_KEYBOARD_LL`
  из `AcGenral.DLL`.
- `cache/game_alttab.ps1`, `cache/game_alttab2.ps1`, `cache/keydelivery.ps1`,
  `scratch/fux.c`, `scratch/keymon.c` — замеры подавления hotkey.
- `scratch/hookspy/` — RE-обвязка этого раздела: `hookspy.dll` (инлайн-патч
  `user32!SetWindowsHookExA/W` с логом), `launch.exe` (запуск с инъекцией),
  `dllprobe.exe` (загрузка DLL в свой процесс), скрипты
  `hotkeys.ps1`, `phases.ps1`, `poll.ps1`, `ssr.ps1`, `suspend.ps1`.
- `tools/measure/alttab_ok.ps1` — приёмочный замер hotkey: запускает игру,
  жмёт `Alt+Tab` (ищет окно переключателя), проверяет уход и возврат
  foreground, `Win` («Пуск»), отвечает ли окно (`SendMessageTimeout`).
- `scratch/proxy/` — прототип прокси-`DDraw.dll`, который через IAT-патч
  `user32!NtUserSetWindowsHookEx` логирует и (по env `HOOKPROXY_BLOCK=1`)
  блокирует установку `WH_KEYBOARD_LL`. Собран как `DDraw.dll` + `dgv/DDraw.dll`
  (реальный dgVoodoo). Не для установки: инлайн-патчи кода user32 ломают
  dgVoodoo, а IAT-вариант заблокировал бы и легитимные хуки; оставлен как
  инструмент разведки.
