# SCP: Am I Alive?

Rust-first SCP-проект: ядро Hybrid, нативные SCP-плагины, клиент и лаунчер.
Работа по подготовке v1.0.0 ещё не означает, что стабильный релиз опубликован.
Готовность подтверждают успешные проверки конкретного тега и его реальные Assets.

## Скачать и запустить

Откройте [Releases](https://github.com/seawye/scp/releases).
Для игры нужен `SCP-Launcher-Client-Windows-x64.zip`, для своего сервера —
`SCP-Complete-Server-Windows-x64.zip`. Скачайте также `SHA256SUMS`.
Если нужного архива нет, проверенная сборка ещё не опубликована; не используйте
случайные сборки из других репозиториев как замену.

- [Установка и контрольные суммы](INSTALL.md)
- [Сервер, карта, плагины](SERVER_SETUP.md)
- [Клиент, авторизация, ресурс-пак](CLIENT_SETUP.md)
- [Изменения и ограничения](RELEASE_NOTES.md)
- [Сборка и релизный конвейер](tools/release/README.md)

## Репозиторий

| Путь | Содержимое |
| --- | --- |
| `server/` | Rust-ядро Hybrid и совместимость с Minecraft |
| `server/plugins/scp/` | Нативный Rust workspace SCP-плагинов |
| `client/crates/` | Игровой клиент, протокол, подготовка ресурсов |
| `client/launcher/` | Отдельный workspace лаунчера |
| `client/resource-pack/` | Оригинальный ресурс-пак проекта |
| `.github/workflows/` | Активные Actions единого репозитория |
| `tools/release/` | Упаковка, проверки и инструкции разработчику |

Вложенные `server/.github` и `client/.github` сохранены как исходные материалы,
но GitHub не запускает workflow из этих папок. Активные сборки находятся в корне.
Оригинальные `LICENSE`, `NOTICE`, `LICENSES` и `THIRD_PARTY_NOTICES.md` сохранены.
Клиент и лаунчер основаны на [Horizon](https://github.com/horizon-rust/horizon)
от участников Horizon: GNU LGPL-3.0-or-later, более ранний код — MIT.
Полные тексты и сторонние уведомления находятся в `client/LICENSE`,
`client/LICENSES/` и `client/THIRD_PARTY_NOTICES.md` и включаются в клиентский архив.
Исходники этой модификации: https://github.com/seawye/scp
Проект не является официальным продуктом Mojang, Microsoft или SCP Wiki.
