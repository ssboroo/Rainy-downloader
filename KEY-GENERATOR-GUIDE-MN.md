# Админы заавар
Windows PowerShell дээр Python 3.12, Node 22, Inno Setup 6 суулгана.
```powershell
py -3.12 -m venv .build-venv
.\.build-venv\Scripts\python.exe -m pip install -r requirements-desktop.txt pyinstaller==6.16.0
.\.build-venv\Scripts\python.exe -m PyInstaller --onefile --windowed --name RAINY-Key-Generator --paths . --distpath release key_generator/entry.py
.\release\RAINY-Key-Generator.exe
```
12+ тэмдэгттэй нууц үг үүсгэнэ. Public key экспортлоно. Нууц PEM файлыг хэнд ч илгээхгүй, Git-д оруулахгүй.
Хэрэглэгчийн Device ID, захиалгын дугаар оруулж лиценз үүсгэнэ; clipboard-оос хэрэглэгчид явуулна.
ISSUED нь идэвхжүүлсэн гэсэн үг биш. Хэрэглэгчийн PRO дэлгэц, ID, захиалгыг шалгасны дараа ACTIVATED товчоор баталгаажуулсан тэмдэглэл оруул.
Сэргээхдээ хуучин бүртгэл сонгон шинэ ID оруулж Сэргээх лиценз дарна; баримтыг шалгаж баталгаажуулна. Хуучин нь RESTORED, шинэ нь ISSUED. REVOKED нь зөвхөн админ бүртгэл.
Key backup болон SQLite backup товчоор хоёр тусдаа файлыг шифрлэсэн хадгалалтанд нөөцөл. DB restore нь өмнөх DB-г нөөцөлнө. Private key сэргээхдээ програмыг хааж, шинэ хоосон админ профайл дахь %LOCALAPPDATA%\RAINYKeyGenerator\private_key.pem рүү шифрлэгдсэн backup-аа хуулан нээж анхны нууц үгээ оруул. Дараа нь DB restore ашиглана. Нууц үг алдагдвал сэргээх боломжгүй.
