# RAINY Downloader — Offline лицензийн архитектур

## Баталгаажсан шаардлага
- FREE: 10 видео таталт; PRO: 50,000₮ нэг удаагийн төлбөр, Lifetime, нэг төхөөрөмж.
- Downloader-д зөвхөн Ed25519 public key байрлана. Signing private key зөвхөн админ Key Generator-ийн тусдаа орчинд байна.
- Лиценз нь бүтээгдэхүүн, хувилбар, license ID, төхөөрөмжийн hash, үүсгэсэн огноог агуулж гарын үсгээр баталгаажна.
- SQLite бүртгэл болон хэрэглэгчийн нөөц хуулбар байна.

## Хязгаарлалт ба сэргээх
Офлайн горимд хэрэглэгчийн компьютер дээрх лицензийн төлөвийг серверээс шалгах боломжгүй. Windows reinstall эсвэл төхөөрөмжийн суурь ID өөрчлөгдвөл хэрэглэгч шинэ Device ID-г Key Generator операторт илгээнэ. Оператор хуучин license ID-г шалгаж, шинэ төхөөрөмжид зориулсан recovery лиценз гаргана. Үүнийг зөвхөн гар аргаар бүртгэнэ. Сервергүй тул өөр компьютерт нэгэн зэрэг хуулсан эсэх, хуучин түлхүүрийг алсаас хүчингүй болгохыг глобал түвшинд баталгаажуулах боломжгүй.

Device ID нь Windows MachineGuid дээр тулгуурласан SHA-256 fingerprint. Windows-ийг дахин суулгах эсвэл эх хавтан солиход өөрчлөгдөж болно. Тиймээс recovery процесс зайлшгүй. Fingerprint нь абсолют hardware lock биш.

FREE таталтын тоолуур локал SQLite-д байна. Хамгаалалттай Windows төхөөрөмжийн storage/DPAPI seal болон backup механизмыг production хувилбарт нэмж холбох шаардлагатай; одоогийн SQLite тоолуурыг хэрэглэгч database-аа устгах замаар reset хийх эрсдэлтэй.

## Одоогийн аудитын эхлэл
- Existing queue/history/settings database: `%LOCALAPPDATA%\\RAINYDownloader\\data\\queue.db`.
- Existing app uses Python + CustomTkinter, SQLite, PyInstaller and Inno Setup.
- Existing installer currently builds one GUI executable and one Native Messaging executable.
- Existing validation covers CI tests, packaged GUI launch and installer build, but not actual Windows user install/uninstall or browser/site E2E.
- Licensing modules must be wired into enqueue/download completion and packaged as a separate admin EXE before production release.
