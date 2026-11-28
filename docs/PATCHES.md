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

## Отменённые

- **indirectsound / single-core launcher** (из стороннего Win11-фикса) — не
  используем: на Windows 10 игра работает без них (решение пользователя,
  28.11.2026).
- **fake-fullscreen dgVoodoo** (`FullScreenMode=true`, `FullscreenAttributes=fake`)
  — переключает режим монитора во время игры (замер: 3840×2160 → 2688×1512 →
  3840×2160), даёт «мигание». Отменён в пользу оконного канона.
