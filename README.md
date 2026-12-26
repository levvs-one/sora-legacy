<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/legacy-dark.svg">
  <img src="docs/images/legacy-light.svg" width="112" alt="Sora Legacy">
</picture>

# Sora Legacy

Sora для старых систем: Windows 7, 8 и 8.1, Android 7.<br>Тот же вид, те же ядра и та же защита, что у обычной Sora.

[Sora для новых систем](https://github.com/levvs-one/sora) &nbsp;&nbsp; [Документация](https://legacy.sora.it.com/docs/) &nbsp;&nbsp; [English](README.en.md)

<img src="docs/images/windows-7.png" width="640" alt="Sora на Windows 7 во время загрузки через VPN">

<img src="docs/images/android-7.png" width="640" alt="Sora на Android 7: до подключения и после">

</div>

## Установка

**Windows 7 SP1, 8 и 8.1, 64 бита.** Скачайте файл `Sora-Legacy-Setup` со [страницы релизов](https://github.com/levvs-one/sora-legacy/releases/latest) и запустите его.

**Android 7 и новее.** Скачайте там же файл `android-arm64.apk`, для 32-битного телефона `android-arm.apk`, и откройте его на телефоне.

Установщик Windows без сертификата, поэтому система напишет, что издатель неизвестен. Подробности и решение частых проблем есть в [документации](https://legacy.sora.it.com/docs/).

Sora Legacy и обычная Sora это разные приложения. Выпуски и обновления у каждой свои, на телефоне они ставятся рядом.

## Что проверено

| Система | Состояние |
| --- | --- |
| Windows 7 SP1, 64 бита | Работают TUN, «Прокси», Zapret, все ядра, обновление и удаление. Проверено в виртуальной машине |
| Windows 8 и 8.1, 64 бита | Тот же установщик, на самих системах ещё не проверен |
| Android 7 | Подключается и передаёт трафик, каталог расширений открывается. Проверено в эмуляторе с 1 ГБ памяти |
| Телефоны с 32-битным ARM | Поддержка добавлена, на устройстве ещё не проверена |
| Windows 7, 32 бита, и Android 5–6 | Пока нет |

## Прежний клиент 0.2.4

Раньше под этим именем был другой клиент. Он остаётся в [релизах](https://github.com/levvs-one/sora-legacy/releases/tag/v0.2.4), но больше не развивается и до новой Sora Legacy сам не обновится. Подробности в [описании 0.2.4](docs/0.2.4.md).

## Помочь

Есть живая машина с Windows 7 или старый телефон? Напишите модель и версию системы в [issues](https://github.com/levvs-one/sora-legacy/issues), это поможет проверить Sora на настоящем железе. Об уязвимостях пишите по [SECURITY.md](SECURITY.md).

## Лицензия

Код в этом репозитории распространяется по [GPL-3.0](LICENSE), [сторонние компоненты](THIRD-PARTY-NOTICES.md). Для новой версии действуют [условия Sora](https://github.com/levvs-one/sora/blob/main/LICENSE).
