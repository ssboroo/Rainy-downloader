# RAINY Татагч · Windows

Монгол интерфэйстэй Windows видео/аудио татагч. Видео, аудио тоглуулах үед гарч ирэх браузерын RAINY товчтой.

**[RAINY-Setup.exe татах · хамгийн сүүлийн хувилбар](https://github.com/ssboroo/Rainy-downloader/releases/latest/download/RAINY-Setup.exe)**

[Release](https://github.com/ssboroo/Rainy-downloader/releases/latest) · [Амжилттай Windows build](https://github.com/ssboroo/Rainy-downloader/actions/runs/38711015492)

## Суулгах ба ашиглах

1. RAINY-Setup.exe татаж суулгана. Хэрэглэгч Python, Node эсвэл build хэрэгсэл суулгах шаардлагагүй.
2. Desktop-ийн RAINY Татагч дүрсээр програмыг нээнэ.
3. Браузерын холболт хэсгээс өргөтгөлийн хавтсыг нээж Load unpacked-ээр суулгана. Өргөтгөлийн Options хэсэгт сайтын зөвшөөрлийг өгнө.
4. Видео эсвэл аудио тоглуулах үед **↓ RAINY · Татах** товч гарна. Түр зогсоох, дуусах, таб солих, эсвэл татах холбоос тодорхойгүй үед нуугдана.

Өргөтгөлгүй Windows товчийг идэвхгүй болгосон: идэвхтэй таб дахь медиа тоглолтыг баттай таних боломжгүй байсан. DRM болон тодорхойгүй blob холбоосыг татах товч харуулахгүй; бүх сайт дэмжигдэх баталгаа байхгүй.

## Боломж

- Монгол хэл, цайвар desktop UI.
- MP4 / MP3, боломжит дээд чанар, хавтас сонголт.
- Автомат таталтын дараалал, явц/хурд, цуцлах, дахин татах, түүх.
- Олон холбоос, playlist-ийн сонголт.
- Тоглож буй видео/аудио дээрх браузерын товч; ердийн хуудас, pause, ended үед харагдахгүй.
- Нууц үг/clipboard-ыг background-д уншихгүй; веб Document доторх input-ыг браузерын хаяг гэж авахгүй.

## Шалгасан хүрээ

Windows CI: 43 Python + 9 Node tests, packaged dependency health, missing-tool failure, native host roundtrip, packaged GUI window launch, Inno Setup build амжилттай. Silent installer install/uninstall, браузер бүрийн бодит UIA, бодит сайтын видео таталт болон SmartScreen/code-signing шалгалт хийгдээгүй. Installer unsigned.

[Дэлгэрэнгүй заавар](README-DESKTOP-MN.md) · [Шалгалтын тайлан](VALIDATION-DESKTOP.md) · [Dependencies](THIRD-PARTY-NOTICES.md)

## Offline Lifetime candidate (PR #1)
[Хэрэглэгчийн заавар](CUSTOMER-ACTIVATION-GUIDE-MN.md) · [Админы заавар](KEY-GENERATOR-GUIDE-MN.md) · [Архитектур](LICENSE-ARCHITECTURE-MN.md) · [Шалгалт](WINDOWS-TEST-REPORT.md) · [Аудит](SECURITY-AUDIT.md)

Windows дээр Key Generator-оос экспортолсон public PEM ашиглан:
```powershell
$env:RAINY_PUBLIC_KEY_PATH = 'C:\secure\license_public_key.pem'
powershell -ExecutionPolicy Bypass -File build-tools\build-windows.ps1
```
Output: dist/RAINY/RAINY-Downloader.exe (бүх dist/RAINY хавтастай), release/RAINY-Key-Generator.exe (admin-only), release/RAINY-Setup.exe.
Өмнөх release холбоос нь хуучин хувилбар, шинэ лицензийн build биш. Windows validation дуусахаас өмнө түгээхгүй.
