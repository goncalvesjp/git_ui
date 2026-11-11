# PyInstaller : binaire Linux unique (make linux / linux-native)
a = Analysis(['../main.py'], pathex=['..'], datas=[('../assets/icon.png', 'assets'), ('../LICENSE', '.'), ('../VERSION', '.')], excludes=['PyQt6.QtMultimedia', 'PyQt6.QtWebEngineCore'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='git-ui', console=False)
