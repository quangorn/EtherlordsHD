# Etherlords HD patch

Неофициальная HD-модификация игры **Демиурги** (Etherlords, Nival
Interactive, 2001, GOG-переиздание 1.07):

- интерфейс, шрифты и курсоры в HD, независимо от системного масштабирования Windows;
- целевые разрешения 16:9: 1920×1080, 2560×1440, 3840×2160;
- borderless fullscreen с корректным aspect ratio через dgVoodoo2 (последняя версия);
- HD-ассеты интерфейса, курсоров и текстур карты;
- ускоренный вход в игру (intro-ролики) — отдельным модулем;
- патчи, инструменты, замеры и документация — открытые.

## Правовая модель проекта

- Игра проприетарная. **Бинарные файлы и ассеты игры в репозиторий не входят**:
  exe, dll, `.res`, `.tsr`, `.map`, `.bik`, mp3, bmp — ничего из поставки.
- В репозитории хранится только **авторское**: исходники инструментов (Python),
  исходники hook-DLL (C++), `.diff`-патчи для exe, конфиги, документы, манифест
  с md5 и константами.
- Пользователь обязан купить игру; его копия — источник для применения патчей
  (все инструменты читают игру без записи; запись — только явным `--install`).
- HD-пак апскейлов и архив pristine **не публикуются**: они приватны.
- Код распространяется под MIT (см. `LICENSE`).

## Состояние

Сейчас в репозитории **только скелет**: конфиг, пути, документация, заготовки
директорий. Манифест установки, инструменты разбора `.res`, хуки и патчи ещё не
созданы — см. `docs/STATE.md` (план по фазам) и `docs/INDEX.md`.

## Быстрый старт

1. Установлена игра Etherlords (GOG 1.07).
2. Скопируйте `config.example.toml` → `config.toml`, заполните пути.
3. Проверить состояние:

```
python3 tools/check_state.py --quick   # строгая быстрая проверка кода
python3 tools/check_state.py           # все файлы + лишние
```

Манифест собирается из вашего архива: `python3 tools/base/make_manifest.py`.

4. Обвязка dgVoodoo2 (borderless, без смены режима монитора):

```
python3 tools/install/dgvoodoo.py --install --res 3840x2160 --fullscreen 0
```

`--res` — разрешение рабочего стола: в оконном режиме только оно даёт
полноэкранную картинку 1:1 (см. `docs/OBSERVATIONS_ENGINE.md`).

5. Вернуть горячие клавиши (`Alt+Tab`, `Win`): установщик GOG регистрирует
   базу совместимости с шимом `IgnoreAltTab`, которая глушит их, пока игра
   жива:

```
python3 tools/install/compat_ignorealttab.py --status      # без админа
python3 tools/install/compat_ignorealttab.py --uninstall   # нужен админ
```

Приёмка — `tools/measure/alttab_ok.ps1` (см. `docs/PATCHES.md`,
`compat-ignorealttab`).

## План по фазам

| Фаза | Содержание | Гейт |
|------|-----------|------|
| 0 | Скелет репо, конфиг, пути, манифест установки (md5), read-only checker | конфиг валиден, все файлы проверяются и восстанавливаются |
| 1 | Форматы `.res`/`MMP`/`.tsr`: распаковка и побайтовая пересборка, инвентарь ассетов | roundtrip идентичен, инвентарь в `docs/OBSERVATIONS_TEXTURE.md` |
| 2 | Замеры UI на 1080p/1440p/4K: что масштабируется, где DDraw, где GDI/MFC | закон масштабирования в `docs/OBSERVATIONS_UI.md` |
| 3 | RE движка: устройство/бэкбуфер, `Blt/BltFast`, GDI-контексты, курсор; выбор внедрения | `docs/PATCHES.md` + proof-of-concept скейлера |
| 4 | Масштабирование UI (`k = высота/768`), borderless 4K, AR | играбельные 1080p/1440p/4K |
| 5 | HD-ассеты: интерфейс, курсоры, тайлы, текстуры существ; сборка `.res` | HD-пак собирается и откатывается |
| 6 | Установщик/деинсталлер, skip-intro, checker, документация, GitHub | релиз |

## Структура репозитория

```
paths.py                общая конфигурация путей (config.toml)
config.example.toml     шаблон конфига (без личных путей)
release/                манифест, allowlist, патч-файлы (*.patch, *.diff)
tools/res/              контейнеры .res, текстуры MMP, тайлсеты .tsr
tools/exe/              PE-утилиты, реестр патчей exe, apply/restore
tools/hook/             исходники HD-DLL (C++): перехват DDraw/GDI, скейлер
tools/fonts/            GDI-метрики и масштабирование шрифтов
tools/measure/          скриншоты, замеры геометрии UI, приёмка hotkey
tools/install/          установщик, деинсталлер, skip-intro, снятие GOG-шима
patches/                авторские исходники патчей (C++, diff), без игровых файлов
docs/                   INDEX, STATE, PATCHES, PIPELINE, TOOLS, OBSERVATIONS_*, PITFALLS
```

`build/`, `cache/`, `scratch/`, `backup/`, `vendor/` — рабочие директории,
в git не входят (`.gitignore`).

## Ключевые факты

- `Etherlords.exe` — MSVC6/MFC, рендер через `DDRAW.dll` (`DirectDrawCreateEx`),
  2D-текст через GDI (`CreateFontA`, `ExtTextOutA`, `SetMapMode`), DPI-манифеста нет.
- Игровая логика — `etherlords.dll` (5.4 МБ).
- Ассеты: `.res`-контейнеры (магия `0x019CE23C`), текстуры `MMP` (16 бит, мипы),
  карта `tileset.tsr`, миссии `maps/*.map`, ролики `Resources/Movies/*.bik`.
- Текущая обвязка: dgVoodoo2 2.87.1 (`DDraw.dll`, `D3DImm.dll`), IndirectSound
  (`dsound.dll`), single-core launcher. Подробности — `docs/STATE.md`.

## Документация

Начинать с `docs/INDEX.md`: `docs/STATE.md` — состояние и факты; дальше — по мере
появления: `PATCHES.md`, `PIPELINE.md`, `TOOLS.md`, `OBSERVATIONS_*.md`,
`PITFALLS.md`, `CONTRADICTIONS.md`.
