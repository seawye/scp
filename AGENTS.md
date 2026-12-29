# AGENTS.md — SCP: Am I Alive?

Справочник для ИИ-агентов, работающих над проектом **SCP: Am I Alive?**.

> **Безопасность:** Никогда не коммитьте токены, пароли, приватные SSH-ключи, `.env` или файлы сессий в репозиторий.

---

## 1. GitHub и доступ

- **Аккаунт:** `seawye`
- **Основной единый репозиторий:** `https://github.com/seawye/scp` (`git@github.com:seawye/scp.git`)
  - `server/` — Rust-ядро сервера (на базе Hybrid) + SCP Rust-плагины (`server/plugins/scp/`)
  - `client/` — Rust-клиент и GPUI-лаунчер (`client/crates/`, `client/launcher/`)
- **Исходные / связанные репозитории:**
  - `seawye/hybrid` — отдельное серверное ядро (**НЕ удалять**, ветка `scp/integration` @ `023f9459d`).
  - `seawye/hybrid-bukkit-layer` — Bukkit/Paper слой (архивный/справочный).
  - `seawye/testclient` — исходный репозиторий клиента/лаунчера (ветка `scp/integration` @ `26e4349a`).
- **Как настроен доступ на локальном ПК (без секретов):**
  - Git over SSH: `C:\Users\User\.ssh\config` (`Host github.com`, ключ `id_ed25519_rionix_fedprojects`).
  - GitHub CLI (`gh`): `C:\Users\User\.local\bin\gh.exe` (в `PATH`, авторизован под `seawye` через системный keyring).
  - Проверка авторизации: `gh auth status`

---

## 2. Локальные директории (`C:\Users\User\Desktop\scp\`)

| Путь | Назначение |
| --- | --- |
| `scp-repo\` | **Основная рабочая копия** `seawye/scp` (`server/`, `client/`, `README.md`, `AGENTS.md`) |
| `builds\client\scp-windows-x64\scp-client.exe` | Готовый собранный клиент (Windows x64) |
| `builds\client\scp-windows-x64\resources\` | Подготовленная папка ресурсов + `assets\scp\manifest.toml` + кэш `horizon-data.bin` |
| `builds\server\hybrid.exe` | Готовый собранный сервер (Windows x64, `Hybrid 0.1.0-beta.35`) |
| `builds\server\start-server.bat` | Скрипт запуска сервера (`0.0.0.0:25565`) |
| `hybrid\` | Локальный клон `seawye/hybrid` (ветка `scp/integration`, worktrees в `worktrees\`) |
| `testclient\` | Локальный клон `seawye/testclient` (ветка `scp/integration`, worktrees в `worktrees\`) |
| `hybrid-bukkit-layer\` | Локальный клон `seawye/hybrid-bukkit-layer` |

---

## 3. Окружение и железо (КРИТИЧНО)

- **ОС:** Windows 10 x64 (`AMD64`), оболочка **Windows PowerShell 5.1** (не использовать bash-синтаксис, `&&` и `||`).
- **Железо:** **3.4 GB RAM, 2 CPU** (`AMD Athlon Silver 3050U`).
- **Правило сборок:** **НЕ запускать тяжёлые локальные `cargo build --release`** на этом ПК — они упираются в 3.4 GB RAM.
  - Все полные сборки, `clippy` и тесты гонять в **GitHub Actions**:
    - Клиент/лаунчер (в `seawye/testclient`): `.github/workflows/build-windows.yml`
    - Сервер (в `seawye/hybrid`): `.github/workflows/ci.yml` и `.github/workflows/hybrid-dist.yml`
  - Локально делать только лёгкие операции: правки кода, `git`, Python-скрипты, `gh run list/view/download`, и смоук-запуски уже готовых `.exe`.

---

## 4. Ключевые файлы для разработки

### Главное меню и UI клиента (`scp-repo\client\`)
- `crates\horizon-client-render\src\scp_menu.rs` — SCP-оформление главного меню, палитра, `MenuStyle`.
- `crates\horizon-theme\src\scp.rs` — дизайн-токены SCP Foundation.
- `crates\horizon-client\src\title\draw.rs` — отрисовка экрана меню и кнопок.
- `crates\horizon-client\src\title\splash.rs` — сплэш-тексты.
- `crates\horizon-client\src\title.rs` — логика и состояние главного меню.
- `crates\horizon-client\src\game\interface\startup_menu.rs` — переходы и стартовое меню.
- `crates\horizon-client-render\src\scp_hud.rs` — SCP HUD.
- `crates\horizon-client-render\src\scp_models.rs` — SCP модели/анимации.
- `crates\horizon-assets\src\scp_assets.rs` и `crates\horizon-client\assets\scp\manifest.toml` — реестр и манифест SCP-ассетов.
- `crates\horizon-client\src\scp_net.rs` и `crates\horizon-protocol\src\scp\` — SCP сетевой протокол.

### Лаунчер (`scp-repo\client\launcher\`)
- Отдельный Cargo workspace (`client\launcher\Cargo.toml`) на `gpui-fast`.
- Локализация: `client\launcher\lang\en.json` (тест `i18n::tests::the_english_source_catalog_covers_every_string_the_code_asks_for` требует точного соответствия ключей коду).

### Сервер и SCP-плагины (`scp-repo\server\`)
- Плагины SCP: `server\plugins\scp\` (`scp-core`, `scp-bundle`, `scp-entities`, `scp-comms`, и др.).
- Сборка дистрибутива: `server\.github\workflows\hybrid-dist.yml` (использует релиз `bukkit-layer-v0.1.43`).
- Кодогенератор событий плагинов: `server\crates\hybrid-plugin\tests\generated.rs` (лимит `xtask lints`: макс. 1500 строк на файл).

---

## 5. Проверка готовых сборок (Smoke Tests)

- **Клиент:** `C:\Users\User\Desktop\scp\builds\client\scp-windows-x64\scp-client.exe`
  - Автоматически подхватывает `resources\` рядом с `.exe` (логика в `launch_options.rs`).
  - Ресурсы пропатчены для совместимости (`DataVersion 5141`, `fluid_state_definitions` 26.4, `minecraft:entity.parrot.imitate.frostbite` в отсортированном `command-registries.json`).
  - Проверен живой запуск с `--world SCPTest --render-distance 4` (загружает мир, рендерер Vulkan и аудио, строит `horizon-data.bin`).
- **Сервер:** `C:\Users\User\Desktop\scp\builds\server\start-server.bat`
  - Поднимается за ~11с и слушает `0.0.0.0:25565`.

---

## 6. Правила работы

1. Общение с пользователем — на русском; код и комментарии в коде — на английском.
2. Сохранять все оригинальные файлы `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`.
3. Не удалять `seawye/hybrid`.
4. Не мерджить непроверенные изменения в `main`.
5. Все тяжёлые сборки и тесты — через GitHub Actions.
