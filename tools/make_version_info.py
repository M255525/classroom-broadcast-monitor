"""產生 PyInstaller 的 Windows 版本資訊檔（exe 內容的「詳細資料」：產品名稱、版本、著作權）
有版本資訊的程式比較不會被防毒誤判。用法：python tools/make_version_info.py teacher|student 輸出檔"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "..", "app", "common.py"), encoding="utf-8").read()
ver = re.search(r'VERSION = "(.+?)"', src).group(1)
nums = tuple(int(x) for x in (ver.split(".") + ["0", "0", "0"])[:4])
role = sys.argv[1]
name = {"teacher": "ClassroomTeacher", "student": "ClassroomStudent"}[role]
desc = {"teacher": "Classroom Broadcast Monitor - Teacher", "student": "Classroom Broadcast Monitor - Student"}[role]
text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Mark Tsai'),
      StringStruct('FileDescription', '{desc}'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', '{name}'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 Mark Tsai. MIT License.'),
      StringStruct('OriginalFilename', '{name}.exe'),
      StringStruct('ProductName', 'Classroom Broadcast Monitor'),
      StringStruct('ProductVersion', '{ver}'),
      StringStruct('Comments', 'https://github.com/M255525/classroom-broadcast-monitor')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
open(sys.argv[2], "w", encoding="utf-8").write(text)
print(name, ver)
