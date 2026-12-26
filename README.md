<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/legacy-dark.svg">
  <img src="docs/images/legacy-light.svg" width="112" alt="Sora Legacy">
</picture>

# Sora

Sora для старых систем: Windows 7, 8 и 8.1, Android 7.<br>Тот же вид, те же ядра и та же защита, что у обычной Sora.

[Sora для новых систем](https://github.com/levvs-one/sora) &nbsp;&nbsp; [Документация](https://sora.it.com/docs/) &nbsp;&nbsp; [English](README.en.md)

<img src="docs/images/windows-7.png" width="640" alt="Sora на Windows 7 во время загрузки через VPN">

<img src="docs/images/android-7.png" width="640" alt="Sora на Android 7: до подключения и после">

</div>

## Что готово

| Система | Состояние |
| --- | --- |
| Windows 7 SP1, 64 бита | Работают TUN, «Прокси», Zapret, все ядра, обновление и удаление. Проверено в виртуальной машине |
| Windows 8 и 8.1, 64 бита | Тот же установщик, на самих системах ещё не проверен |
| Android 7 | Подключается и передаёт трафик, каталог расширений открывается. Проверено в эмуляторе с 1 ГБ памяти |
| Телефоны с 32-битным ARM | Поддержка добавлена, на устройстве ещё не проверена |
| Windows 7, 32 бита, и Android 5–6 | Пока нет |

Новой версии для скачивания ещё нет. Она появится в [релизах Sora](https://github.com/levvs-one/sora/releases).

## Что изменилось

Раньше Sora Legacy была отдельным клиентом со своим интерфейсом. Теперь это обычная Sora, собранная так, чтобы работать на старых системах: движок интерфейса и ядра пересобраны под Windows 7. Новые возможности и исправления приходят сразу в обе.

## Прежний клиент 0.2.4

Он остаётся в [релизах](https://github.com/levvs-one/sora-legacy/releases/tag/v0.2.4), но больше не развивается. Готового установщика для Windows в нём нет, а его файлы для Android на устройствах не проверялись. Подробности в [описании 0.2.4](docs/0.2.4.md).

## Помочь

Есть живая машина с Windows 7 или старый телефон? Напишите модель и версию системы в [issues](https://github.com/levvs-one/sora-legacy/issues), это поможет проверить Sora на настоящем железе. Об уязвимостях пишите по [SECURITY.md](SECURITY.md).

## Лицензия

Код в этом репозитории распространяется по [GPL-3.0](LICENSE), [сторонние компоненты](THIRD-PARTY-NOTICES.md). Для новой версии действуют [условия Sora](https://github.com/levvs-one/sora/blob/main/LICENSE).
