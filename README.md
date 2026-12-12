# mc-keybind-editor

一个用来离线修改 Minecraft Java 版快捷键的桌面工具（基于 Python + PySide6，支持 Windows / macOS / Linux）。

装完大型整合包之后，每次为了处理几十上百个键位冲突都得启动游戏太折腾了。这个工具直接读取 `.minecraft` 里的 `options.txt` 和各处语言文件，不用开游戏就能把键位理顺。

## 主要功能

- **多版本、多加载器**：扫描 `.minecraft` 目录下所有带 `options.txt` 的实例，支持 **1.7.10 ~ 26.3**（兼容旧版 LWJGL2 键码和现代 GLFW 键名），支持 **Fabric、NeoForge 和 1.21 以下的 Forge**。
- **动作名称与模组识别**：从原版资源索引、客户端 JAR、模组 JAR（含内嵌 JiJ）、已启用资源包，以及 KubeJS / OpenLoader / Paxi 等实例语言文件中提取翻译（支持 `.json` / `.lang` / `.properties`）。按「中文译名 → 英文原名 → 原始动作标识」优先显示，无法确认归属的直接标「未知」。
- **键鼠视图与冲突排查**：动作列表和交互式键鼠图联动，高亮已绑定和冲突按键，点键盘上的键就能直接筛出对应动作。支持搜索、按模组/状态筛选、按键录入、修饰键设置、解绑与还原。
- **方案与整合包同步**：支持保存和套用全局方案或单模组方案，也支持在实例之间按差异同步（将更新 / 目标缺失 / 已一致）。匹配只认稳定的动作标识，不跨模组瞎猜。
- **防误写保护**：保存前会检测运行中的 Minecraft 进程，游戏开着时不让写入；写入前自动备份 `options.txt`，通过同目录临时文件原子替换并回读校验，出问题会自动回滚。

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

## 运行测试

```bash
python -m unittest discover -s tests -v
```

## 打包

- **Windows**：运行 `.\scripts\build_windows.ps1`，产物在 `dist\MCKeybindEditor` 和 `dist\MCKeybindEditor-windows-x64.zip`
- **macOS**：运行 `bash scripts/build_macos.sh`
- **Linux**：运行 `bash scripts/build_linux.sh`

仓库里也配好了 `.github/workflows/release.yml`，打 `v*` 标签或手动触发就能构建三平台压缩包。

## 开源协议

基于 [MIT License](LICENSE) 开源。
