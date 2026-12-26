# 飓风战魂 3D (`beyblade-duel-3d`)

零外部依赖的浏览器端 **3D 陀螺竞技与五层可拆卸混装工坊**：原生 WebGL1 自定义 PBR/IBL 着色器、内置 glTF 2.0 (`.glb`) 解析器、2D FX 特效层与 Web Audio 程序化音效引擎，配套 4 系 × 5 层可互换精模与 4 张 PBR 精模战盘。

## 快速开始（本机满帧游玩）

请通过本地 HTTP 服务打开（浏览器会拦截 `file://` 直接读取 `.glb` 模型）：

- **Windows**：双击 `start_game.bat`
- **macOS / Linux / 任意平台**：
  ```bash
  node serve_game.js
  ```
  自动监听 `http://127.0.0.1:8090/beyblade_duel_3d.html`（端口被占用时顺延至 `8099`）并自动打开浏览器；无头环境加 `--no-open`。

## 项目结构

```text
beyblade-duel-3d/
├── index.html                           # 静态托管入口跳转
├── beyblade_duel_3d.html                # 主应用（WebGL1 + glTF 2.0 + FX + 音效）
├── serve_game.js                        # 零依赖跨平台静态服务器
├── start_game.bat                       # Windows 一键启动脚本
├── assets/models/
│   ├── attack/ defense/ stamina/ balance/   # 4 系 × 5 层 + assembled（24 GLB）
│   ├── gale/                            # 早期原型（6 GLB，当前无代码引用）
│   └── maps/                            # 4 张 PBR 精模战盘（sky_overpass / twin_valley / hex_wave / quad_dome）
└── blender_assets/
    ├── *.blend / renders/               # Blender 工程与预览渲染图
    └── scripts/
        ├── build_all_4_beyblades.py     # 四系 20 零件 Blender 生成脚本
        ├── build_sky_overpass_map.py    # 立交天桥战盘 Blender 生成脚本
        ├── build_other_stadiums.py      # 其余 3 张战盘 Blender 生成脚本（兼容 4.0+/5.x）
        ├── export_other_stadiums_glb.py # 纯 Python 零依赖 3 战盘 GLB 导出器
        ├── check_sky_overpass_sync.py   # 21 项立交天桥几何常量同步校验
        └── build_gale_beyblade.py       # 早期烈风原型脚本
```

## 常用校验与资产生成命令

```bash
# 校验立交天桥战盘几何常量与前端 1:1 同步（无需 Blender）
python3 blender_assets/scripts/check_sky_overpass_sync.py

# 纯 Python 重新导出 3 张非圆战盘 PBR GLB（无需 Blender）
python3 blender_assets/scripts/export_other_stadiums_glb.py

# 使用本机 Blender（4.0+ / 5.2+ / 5.3）重新生成 .blend / .glb / 渲染图
blender --background --python blender_assets/scripts/build_all_4_beyblades.py
blender --background --python blender_assets/scripts/build_sky_overpass_map.py
blender --background --python blender_assets/scripts/build_other_stadiums.py
```

所有脚本已采用基于 `__file__` 的相对路径，并支持通过 `BEYBLADE_WORKSPACE` 环境变量覆盖根目录。

更多历史迁移背景与五层通用接口规范见 [HANDOFF.md](./HANDOFF.md)。
