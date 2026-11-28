# tools/measure/

Замеры ввода и геометрии UI (скриншоты — на фазе из `README.md`).

- `alttab_ok.ps1` — приёмка `Alt+Tab` / `Win` при запущенной игре:
  `powershell -NoProfile -ExecutionPolicy Bypass -File tools/measure/alttab_ok.ps1 -GameDir "<install>"`.
  Проверяет появление окна переключателя, уход и возврат foreground, открытие
  «Пуска» и ответ окна игры (`SendMessageTimeout`). Это приёмочный замер
  патча `compat-ignorealttab` (`docs/PATCHES.md`). Игра запускается и
  останавливается скриптом; запуск игры — только с разрешения владельца копии.
