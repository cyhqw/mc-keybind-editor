# mc-keybind-editor

一个用来修改 Minecraft Java 版快捷键的桌面工具（基于 Python + PySide6 Essentials）。

Windows 版使用精简的 Qt Essentials 组件，并打包为单个可执行文件；不包含应用未使用的 QML、WebEngine 等 Qt 扩展。

为了处理键位冲突启动游戏太折腾了。这个工具直接读取 `.minecraft` 里的 `options.txt` 和各处语言文件，不用开游戏就能把键位理顺，同时提供了实用的按键方案功能。

## 主要功能

- **多版本、多加载器**：扫描 `.minecraft` 目录下所有带 `options.txt` 的实例，支持 **1.7.10 ~ 26.3**（兼容旧版 LWJGL2 键码和现代 GLFW 键名），支持 **Fabric、NeoForge 和 1.21 以下的 Forge**。
- **动作名称与模组识别**：从原版资源索引、客户端 JAR、模组 JAR（含内嵌 JiJ）、已启用资源包，以及 KubeJS / OpenLoader / Paxi 等实例语言文件中提取翻译（支持 `.json` / `.lang` / `.properties`）。按「中文译名 → 英文原名 → 原始动作标识」优先显示，无法确认归属的标「未知」。
- **键鼠视图与冲突排查**：动作列表和交互式键鼠图联动，高亮已绑定和冲突按键，点键盘上的键就能直接筛出对应动作。支持搜索、按模组/状态筛选、按键录入、修饰键设置、解绑与还原。
- **方案与整合包同步**：支持保存和套用全局方案或单模组方案，也支持在实例之间按差异同步（将更新 / 目标缺失 / 已一致）。


## 从源码运行

需要 Python 3.11 及以上版本：

```bash
pip install -r requirements.txt
python main.py
```

也可以在启动时直接指定 `.minecraft` 目录：

```bash
python main.py "D:\path\to\.minecraft"
```

设置和已保存的按键方案默认存放在程序所在目录下的 `mke` 文件夹（源码运行时为项目根目录，打包后为 exe 同目录；内含 `settings.json`、`profiles/`）。该目录不可写时回退到 `~/.mc-keybind-editor`，也可用环境变量 `MC_KEYBIND_EDITOR_DATA_DIR` 指定其他位置。


## 打包

- **Windows**：运行 `.\scripts\build_windows.ps1`，单文件程序位于 `dist\windows-portable\MCKeybindEditor.exe`，并生成 `dist\MCKeybindEditor-windows-x64.zip`
- **macOS**：运行 `bash scripts/build_macos.sh`
- **Linux**：运行 `bash scripts/build_linux.sh`


## 开源协议

基于 [MIT License](LICENSE) 开源。
