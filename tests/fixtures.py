from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Dict


def make_zip_bytes(files: Dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(name, data)
    return buf.getvalue()


def write_zip(path: Path, files: Dict[str, bytes | str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_zip_bytes(files))
    return path


def add_asset_object(mc_root: Path, index_id: str, asset_key: str, content: str) -> None:
    raw = content.encode("utf-8")
    sha1 = hashlib.sha1(raw).hexdigest()
    obj_path = mc_root / "assets" / "objects" / sha1[:2] / sha1
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    obj_path.write_bytes(raw)

    idx_path = mc_root / "assets" / "indexes" / f"{index_id}.json"
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    if idx_path.is_file():
        data = json.loads(idx_path.read_text(encoding="utf-8"))
    else:
        data = {"objects": {}}
    data["objects"][asset_key] = {"hash": sha1, "size": len(raw)}
    idx_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_synthetic_minecraft(root: Path) -> Path:
    """Create a rich multi-version, multi-loader .minecraft fixture for acceptance testing."""
    root.mkdir(parents=True, exist_ok=True)

    # --- Vanilla asset indexes ---
    add_asset_object(
        root,
        "1.7.10",
        "minecraft/lang/zh_CN.lang",
        "key.forward=前进\nkey.attack=攻击/摧毁\nkey.jump=跳跃\n",
    )
    add_asset_object(
        root,
        "1.7.10",
        "minecraft/lang/en_US.lang",
        "key.forward=Walk Forwards\nkey.attack=Attack/Destroy\nkey.jump=Jump\nkey.drop=Drop Item\n",
    )
    add_asset_object(
        root,
        "5",
        "minecraft/lang/zh_cn.json",
        json.dumps({"key.forward": "前进", "key.attack": "攻击/破坏", "key.jump": "跳跃"}, ensure_ascii=False),
    )
    add_asset_object(
        root,
        "34",
        "minecraft/lang/zh_cn.json",
        json.dumps({"key.forward": "前进", "key.attack": "攻击/破坏", "key.jump": "跳跃", "key.sprint": "疾跑"}, ensure_ascii=False),
    )

    # --- Instance 1: 1.7.10 Forge (Legacy LWJGL2 + .lang + mcmod.info) ---
    v17 = root / "versions" / "1.7.10-Forge_10.13.4.1614"
    v17.mkdir(parents=True)
    (v17 / "1.7.10-Forge_10.13.4.1614.json").write_text(
        json.dumps(
            {
                "id": "1.7.10-Forge_10.13.4.1614",
                "assets": "1.7.10",
                "mainClass": "net.minecraft.launchwrapper.Launch",
                "libraries": [{"name": "net.minecraftforge:forge:1.7.10-10.13.4.1614"}],
            }
        ),
        encoding="utf-8",
    )
    (v17 / "options.txt").write_text(
        "lang:zh_CN\n"
        "fov:0.0\n"
        "key_key.attack:-100\n"
        "key_key.forward:17\n"
        "key_key.jump:57\n"
        "key_key.drop:0\n"
        "key_key.nei.recipe:19:CONTROL\n"
        "key_key.mystery.unbound:0\n",
        encoding="utf-8",
    )
    write_zip(
        v17 / "mods" / "nei-1.7.10.jar",
        {
            "mcmod.info": json.dumps([{"modid": "nei", "name": "NotEnoughItems"}]),
            "assets/nei/lang/zh_CN.lang": "key.nei.recipe=查看合成配方\n",
            "assets/nei/lang/en_US.lang": "key.nei.recipe=Show Recipe\n",
        },
    )

    # --- Instance 2: 1.20.1 Forge (mods.toml + JiJ JAR + .properties + enabled resourcepack) ---
    v20 = root / "versions" / "1.20.1-Forge_47.4.29"
    v20.mkdir(parents=True)
    (v20 / "1.20.1-Forge_47.4.29.json").write_text(
        json.dumps(
            {
                "id": "1.20.1-Forge_47.4.29",
                "assetIndex": {"id": "5"},
                "libraries": [{"name": "net.minecraftforge:forge:1.20.1-47.4.29"}],
            }
        ),
        encoding="utf-8",
    )
    (v20 / "options.txt").write_text(
        'lang:zh_cn\n'
        'resourcePacks:["vanilla","file/CustomChinesePack.zip"]\n'
        'key_key.forward:key.keyboard.w\n'
        'key_key.attack:key.mouse.left\n'
        'key_key.jei.toggleOverlay:key.keyboard.o:CONTROL\n'
        'key_key.embedded.ping:key.keyboard.p\n'
        'key_key.props.action:key.keyboard.unknown\n'
        'key_key.only.english:key.keyboard.k\n'
        'key_key.raw.fallback:key.keyboard.l\n',
        encoding="utf-8",
    )
    embedded_jar = make_zip_bytes(
        {
            "META-INF/mods.toml": '[[mods]]\nmodId="embeddedping"\ndisplayName="Embedded Ping"\n',
            "assets/embeddedping/lang/zh_cn.json": json.dumps({"key.embedded.ping": "内嵌模组标记"}, ensure_ascii=False),
        }
    )
    write_zip(
        v20 / "mods" / "jei-1.20.1.jar",
        {
            "META-INF/mods.toml": '[[mods]]\nmodId="jei"\ndisplayName="Just Enough Items"\n',
            "META-INF/jarjar/metadata.json": json.dumps({"jars": [{"path": "META-INF/jarjar/embeddedping.jar"}]}),
            "META-INF/jarjar/embeddedping.jar": embedded_jar,
            "assets/jei/lang/zh_cn.json": json.dumps({"key.jei.toggleOverlay": "原模组切换JEI"}, ensure_ascii=False),
            "assets/jei/lang/en_us.json": json.dumps(
                {"key.jei.toggleOverlay": "Toggle JEI Overlay", "key.only.english": "English Only Action"}
            ),
            "assets/jei/lang/zh_cn.properties": "key.props.action=\\u5c5e\\u6027\\u6587\\u4ef6\\u52a8\\u4f5c\n",
        },
    )
    # Enabled resource pack overrides JEI's zh_cn translation
    write_zip(
        v20 / "resourcepacks" / "CustomChinesePack.zip",
        {
            "assets/jei/lang/zh_cn.json": json.dumps({"key.jei.toggleOverlay": "资源包覆盖：切换物品栏"}, ensure_ascii=False),
        },
    )

    # --- Instance 3: 1.21.1 Fabric (fabric.mod.json + nested jar + kubejs instance lang) ---
    v21 = root / "versions" / "1.21.1-Fabric"
    v21.mkdir(parents=True)
    (v21 / "1.21.1-Fabric.json").write_text(
        json.dumps(
            {
                "id": "1.21.1-Fabric",
                "inheritsFrom": "1.21.1",
                "assetIndex": {"id": "34"},
                "libraries": [{"name": "net.fabricmc:fabric-loader:0.16.14"}],
            }
        ),
        encoding="utf-8",
    )
    (v21 / "options.txt").write_text(
        "lang:zh_cn\n"
        "key_key.forward:key.keyboard.w\n"
        "key_key.sprint:key.keyboard.left.control\n"
        "key_key.kube.menu:key.keyboard.m\n"
        "key_key.fabriclib.zoom:key.keyboard.c\n"
        "key_key.jei.toggleOverlay:key.keyboard.u\n",
        encoding="utf-8",
    )
    nested_fabric = make_zip_bytes(
        {
            "fabric.mod.json": json.dumps({"id": "fabriclib", "name": "Fabric Zoom Lib"}),
            "assets/fabriclib/lang/zh_cn.json": json.dumps({"key.fabriclib.zoom": "镜头缩放"}, ensure_ascii=False),
        }
    )
    write_zip(
        v21 / "mods" / "mainfabric.jar",
        {
            "fabric.mod.json": json.dumps(
                {
                    "id": "mainfabric",
                    "name": "Main Fabric Mod",
                    "jars": [{"file": "META-INF/jars/fabriclib.jar"}],
                }
            ),
            "META-INF/jars/fabriclib.jar": nested_fabric,
        },
    )
    # Different mod with same action_id? No, give Fabric instance its own kubejs lang resource
    kube_lang = v21 / "kubejs" / "assets" / "kubejs" / "lang"
    kube_lang.mkdir(parents=True)
    (kube_lang / "zh_cn.json").write_text(
        json.dumps({"key.kube.menu": "实例自定义菜单"}, ensure_ascii=False), encoding="utf-8"
    )

    # --- Instance 4: 26.3 NeoForge (neoforge.mods.toml + modern format) ---
    v26 = root / "versions" / "26.3-NeoForge_26.3.0.118"
    v26.mkdir(parents=True)
    (v26 / "26.3-NeoForge_26.3.0.118.json").write_text(
        json.dumps(
            {
                "id": "26.3-NeoForge_26.3.0.118",
                "assetIndex": {"id": "34"},
                "libraries": [{"name": "net.neoforged:neoforge:26.3.0.118"}],
            }
        ),
        encoding="utf-8",
    )
    (v26 / "options.txt").write_text(
        "lang:zh_cn\n"
        "key_key.forward:key.keyboard.w\n"
        "key_key.sprint:key.keyboard.left.control\n"
        "key_key.jei.toggleOverlay:key.keyboard.g\n"
        "key_key.neomod.dash:key.keyboard.v\n",
        encoding="utf-8",
    )
    write_zip(
        v26 / "mods" / "neomod-26.3.jar",
        {
            "META-INF/neoforge.mods.toml": '[[mods]]\nmodId="neomod"\ndisplayName="Neo Dash Mod"\n',
            "assets/neomod/lang/zh_cn.json": json.dumps({"key.neomod.dash": "疾速冲刺"}, ensure_ascii=False),
        },
    )
    write_zip(
        v26 / "mods" / "jei-26.3.jar",
        {
            "META-INF/neoforge.mods.toml": '[[mods]]\nmodId="jei"\ndisplayName="Just Enough Items"\n',
            "assets/jei/lang/zh_cn.json": json.dumps({"key.jei.toggleOverlay": "切换JEI覆盖层"}, ensure_ascii=False),
        },
    )

    return root
