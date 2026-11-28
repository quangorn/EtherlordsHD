# Модель патчей

Реестр патчей проекта. Каждая запись: что меняется, чем ставится, как
проверить, как откатить. Патчи не коммитят игровые файлы: только авторские
конфиги, диффы и скрипты.

## Формат записи

- **ID** — короткое имя.
- **Тип** — `wrapper` (обвязка), `exe` (патч бинаря), `hook` (наша DLL),
  `asset` (перепакованный ресурс), `config` (конфиг игры/обвязки).
- **Файлы** — что появляется/меняется в установке.
- **Установка** — точная команда.
- **Проверка** — команда и ожидаемый результат.
- **Откат** — команда.
- **Состояние** — `в работе`, `готов`, `отменён`.

---

## dgvoodoo-wrapper — обвязка dgVoodoo2

- **ID**: `dgvoodoo-wrapper`
- **Тип**: wrapper
- **Версия**: dgVoodoo2 2.87.6 (релиз 2026-10-25, файлы перезалиты 10-26)
- **Источник**: https://github.com/dege-diosg/dgVoodoo2/releases/tag/2.87.6,
  архив `dgVoodoo2_87_6.zip`, распакован в `cache/dgvoodoo/sdk` (в git не входит).
- **Файлы в игре**: `DDraw.dll`, `D3DImm.dll` (MS/x86), `dgVoodoo.conf`
  (канон — `patches/config/dgVoodoo.conf`).
- **Конфиг**: оконный режим (`FullScreenMode=false`), `WindowedAttributes=borderless,fullscreensize`,
  `OutputAPI=d3d11_fl11_0`, `AppControlledScreenMode=false`,
  `DisableAltEnterToToggleScreenMode=true`, `ForceVerticalSync=true`.
  Обоснование — `docs/OBSERVATIONS_ENGINE.md` («Разрешения и dgVoodoo2»).
- **settings.ini**: `VideoResolution` = разрешение рабочего стола (на текущем
  мониторе 3840x2160), `FullScreen=0`.
- **Установка**:
  ```
  python3 tools/install/dgvoodoo.py --install --res 3840x2160 --fullscreen 0
  ```
- **Проверка**: `python3 tools/install/dgvoodoo.py --status` (DLL 2.8.7.6,
  конфиг на месте) и `python3 tools/check_state.py` (файлы как `EXTRA_ALLOWED`,
  расхождений нет).
- **Откат**: `python3 tools/install/dgvoodoo.py --uninstall` (с бэкапом в
  `backup/dgvoodoo_YYYYmmdd_HHMMSS/`).
- **Состояние**: готов для 4K; при смене монитора — переустановить с нужным
  `--res`.

---

## no-msgfilter-hook — снятие MFC-хуков сообщений

- **ID**: `no-msgfilter-hook`
- **Тип**: exe
- **Файл реестра**: `patches/exe/no-msgfilter-hook.toml`, ставится
  `tools/exe/patch.py`.
- **Что меняет**: два вызова `SetWindowsHookExA` (IAT-слот `0x75633c`)
  заменяются на `mov eax, 1` + nop: `FF 15 3C 63 75 00` → `B8 01 00 00 00 90`.
  sites по якорям:
  `6a006812de6f006aff` offset 9 (`WH_MSGFILTER`, установка `0x6fd96e`) и
  `6a006875f36f006a05` offset 9 (`WH_SYSMSGFILTER`, установка `0x6ff59d`).
  Фиктивный ненулевой `HHOOK` нужен потому, что путь неудачной установки
  (`FUN_006fb0d6`) бросает C++-исключение; результат
  `UnhookWindowsHookEx(1)` нигде не используется.
- **Установка (только на копию)**:
  ```
  python3 tools/exe/patch.py --apply no-msgfilter-hook \
      --target "D:/Games/Etherlords/Etherlords.exe" --out scratch/ell_test/Etherlords.exe
  ```
- **Проверка**: `python3 tools/exe/patch.py --check <file>` (все sites
  `patched`), затем `powershell -File cache/game_alttab.ps1 25 <dir>` —
  ожидается `fg_is_game=False` и `overlay` (`#32768`) после Alt+Tab.
- **Откат**: `python3 tools/exe/patch.py --restore no-msgfilter-hook --target <file>`.
- **Состояние**: **в работе — замер не дал результата.** На копии патч
  применён и игра запущена: Alt+Tab не заработал, foreground остался окном
  игры, `#32768` не появился. MFC-хуки к потере hotkey не относятся
  (`docs/CONTRADICTIONS.md`, `docs/OBSERVATIONS_INPUT.md`). Замер нужно
  повторить при канонической геометрии окна (копия даёт `6720×3780`).

---

## Отменённые

- **indirectsound / single-core launcher** (из стороннего Win11-фикса) — не
  используем: на Windows 10 игра работает без них (решение пользователя,
  28.11.2026).
- **fake-fullscreen dgVoodoo** (`FullScreenMode=true`, `FullscreenAttributes=fake`)
  — переключает режим монитора во время игры (замер: 3840×2160 → 2688×1512 →
  3840×2160), даёт «мигание». Отменён в пользу оконного канона.
