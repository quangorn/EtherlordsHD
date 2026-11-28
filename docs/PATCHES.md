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
      --target "<install>/Etherlords.exe" --out scratch/ell_test/Etherlords.exe
  ```
- **Проверка**: `python3 tools/exe/patch.py --check <file>` (все sites
  `patched`), затем `powershell -File cache/game_alttab.ps1 25 <dir>` —
  ожидается `fg_is_game=False` и `overlay` (`#32768`) после Alt+Tab.
- **Откат**: `python3 tools/exe/patch.py --restore no-msgfilter-hook --target <file>`.
- **Состояние**: **отменён.** На копии патч применён и игра запущена: Alt+Tab
  не заработал, foreground остался окном игры. MFC-хуки к потере hotkey не
  относятся (`docs/CONTRADICTIONS.md`, `docs/OBSERVATIONS_INPUT.md`).
  Настоящая причина — GOG-шим `IgnoreAltTab` (см. `compat-ignorealttab`).
  Реестр оставлен как инструмент RE, в канон не входит.

---

## compat-ignorealttab — снятие GOG-шима `IgnoreAltTab`

- **ID**: `compat-ignorealttab`
- **Тип**: config (база совместимости Windows, вне установки игры)
- **Что меняет**: снимает регистрацию базы совместимости `GOG.com Etherlords`
  (`HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\InstalledSDB`,
  файл `%WINDIR%\AppPatch\CustomSDB\{c0fe3678-3a45-40bf-94f8-37e8877e5fe0}.sdb`,
  шим `IgnoreAltTab`). Шим грузит в процесс игры `AcGenral.DLL`, который ставит
  глобальный `WH_KEYBOARD_LL`-хук и глушит `Alt+Tab`/`Win`/`Ctrl+Esc`/`Alt+Esc`,
  пока игра жива.
- **Почему так, а не патч exe**: хук ставит не игра и не dgVoodoo, а системный
  шим; в exe/`etherlords.dll`/dgVoodoo глобальных хуков нет
  (`docs/OBSERVATIONS_INPUT.md`).
- **Файлы**: эталон базы в git — `patches/compat/GOG-Etherlords-IgnoreAltTab.sdb`
  (572 байта, sha256 `229624dc…5620ba`); в установку игры ничего не пишется.
- **Состояние в системе**: **снято** (28.11.2026), hotkey работают.
- **Установка (снять шим)**:
  ```
  python3 tools/install/compat_ignorealttab.py --status        # без админа
  python3 tools/install/compat_ignorealttab.py --uninstall     # нужен админ
  ```
- **Проверка**: `--status` печатает `state: absent`; приёмочный замер
  `powershell -File tools/measure/alttab_ok.ps1 -GameDir "<install>"`
  — ожидается `alt-tab held: switcher=1`, `after alt-tab: fg=<чужое окно>`,
  `after alt-tab back: fg=<окно игры>`, `game alive=True responding=True`.
- **Откат (вернуть как было)**: `python3 tools/install/compat_ignorealttab.py --restore`
  (ставит базу из `patches/compat/`); после отката горячие клавиши снова
  перестанут работать, пока игра запущена.
- **Примечание**: база матчится по имени `Etherlords.exe`, поэтому действует и
  на копии в `scratch/`. Переустановка GOG-дистрибутива снова её поставит.

---

## Отменённые

- **indirectsound / single-core launcher** (из стороннего Win11-фикса) — не
  используем: на Windows 10 игра работает без них (решение пользователя,
  28.11.2026).
- **fake-fullscreen dgVoodoo** (`FullScreenMode=true`, `FullscreenAttributes=fake`)
  — переключает режим монитора во время игры (замер: 3840×2160 → 2688×1512 →
  3840×2160), даёт «мигание». Отменён в пользу оконного канона.
