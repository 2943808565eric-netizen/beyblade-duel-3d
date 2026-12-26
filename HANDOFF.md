# HANDOFF · 飓风战魂 3D (`beyblade-duel-3d`)

> 更新时间：2026-12-26  
> 迁移目标：将 **3D 陀螺对战项目 (`beyblade-duel-3d`)** 迁移至云端 / GitHub 持续开发与试玩。  
> 版本控制：当前工作区未初始化 `.git`，无提交历史。

---

## 1. 项目目标与技术栈

**项目名称**：飓风战魂 3D · 五层精模可拆卸陀螺对决 (`beyblade-duel-3d` / Modular 3D Beyblade Arena)

- **目标**：构建零外部依赖的浏览器端 3D 陀螺竞技与 5 层可拆卸混装工坊，配合 Blender 5.3 参数化管线产出 4 系 × 5 层 PBR 精模与双层立交天桥战盘。
- **前端引擎**：单文件 HTML5 (`beyblade_duel_3d.html`，4,994 行)
  - 原生 WebGL1 自定义三点 PBR + 程序化 Softbox IBL 着色器，并含战盘超快着色路径 (`pbrMode=2`)。
  - 内置零依赖 glTF 2.0 (`.glb`) 二进制解析器 (`parseGLBToSubmeshes`)。
  - 2D FX Canvas 特效层 + Web Audio API 程序化音效引擎 (`SoundEngine`)。
- **本地服务**：`serve_game.js`（仅依赖 Node.js 内置模块 `http` / `fs` / `path` / `child_process`，无 `npm` 依赖，自动尝试 `127.0.0.1:8090`–`8099`）与 Windows 启动脚本 `start_game.bat`。
- **3D 资产管线**：Blender 5.3 Python (`bpy` / `bmesh`) 程序化建模脚本，生成 `.blend` 工程、31 个 `.glb` 模型及渲染预览图。

---

## 2. 目录结构说明

### 2.1 本次打包内容 (`beyblade-duel-3d-handoff.zip`)

```text
beyblade-duel-3d/
├── HANDOFF.md                                  # 本交接文档
├── beyblade_duel_3d.html                       # 主应用（单文件 WebGL1 + 2D FX + 音频 + glTF 解析）
├── serve_game.js                               # 本地静态资源服务器（默认端口 8090）
├── start_game.bat                              # Windows 一键启动脚本（UTF-8）
├── assets/
│   └── models/
│       ├── attack/                             # 烈焰 BLAZE（5 个分件 + assembled，共 6 个 GLB）
│       ├── defense/                            # 玄岩 AEGIS（5 个分件 + assembled，共 6 个 GLB）
│       ├── stamina/                            # 苍穹 AERO（5 个分件 + assembled，共 6 个 GLB）
│       ├── balance/                            # 烈风 GALE（5 个分件 + assembled，共 6 个 GLB）
│       ├── gale/                               # 早期单机版烈风原型（5 个分件 + assembled，共 6 个 GLB）
│       └── maps/
│           └── sky_overpass_stadium.glb        # 立交天桥双层战盘 v2（1 个 GLB）
└── blender_assets/
    ├── all_4_beyblades.blend                   # 四系 20 零件统一工程
    ├── gale_beyblade.blend                     # 早期烈风原型工程
    ├── sky_overpass_stadium.blend              # 立交天桥双层战盘工程
    ├── renders/                                # 7 张 Blender 预览渲染图 (*.png)
    └── scripts/
        ├── build_all_4_beyblades.py            # 四系 20 零件 + 4 装配体生成脚本
        ├── build_gale_beyblade.py              # 早期烈风原型生成脚本
        └── build_sky_overpass_map.py           # 立交天桥战盘 v2 生成脚本
```

> 已排除 `blender_assets/*.blend1`（Blender 自动备份文件）。

---

## 3. 运行 / 构建 / 测试命令与环境依赖版本

### 3.1 当前开发机环境版本

| 工具 | 版本 / 状态 | 备注 |
| :--- | :--- | :--- |
| Node.js | `v26.15.0` | 运行 `serve_game.js` 所需 |
| npm | `11.21.3` | 本项目**无** `package.json` 及第三方 npm 依赖 |
| Python | `3.12.1` | 可选静态服务 / 打包脚本 |
| Blender | `5.3` (`C:\Program Files\Blender Foundation\Blender 5.3`) | 仅在重新生成 `.blend`/`.glb`/渲染图时需要 |
| Git | 未安装在本地 `PATH` | 建议在目标设备安装并初始化仓库 |

### 3.2 启动运行

- **Windows 一键启动**：双击 `start_game.bat`，或在项目根目录运行：
  ```bat
  node serve_game.js
  ```
  默认启动 `http://127.0.0.1:8090/beyblade_duel_3d.html` 并自动打开浏览器（端口被占用时自动顺延至 `8099`）。
- **云端 / Linux / 无头环境**：
  ```bash
  node serve_game.js --no-open
  # 或使用 Python 内置静态服务器
  python3 -m http.server 8090
  ```

### 3.3 重新生成 3D 资产（可选）

需安装 Blender 5.3，且**运行前需先修改脚本顶部的硬编码 `WORKSPACE` 路径**（见第 4.3 节）：

```bash
blender --background --python blender_assets/scripts/build_all_4_beyblades.py
blender --background --python blender_assets/scripts/build_sky_overpass_map.py
blender --background --python blender_assets/scripts/build_gale_beyblade.py
```

### 3.4 冒烟验证

1. 启动 `node serve_game.js --no-open`。
2. 确认以下路径均返回 `HTTP 200`：
   - `/beyblade_duel_3d.html`
   - `/assets/models/attack/attack_assembled.glb`
   - `/assets/models/maps/sky_overpass_stadium.glb`
3. 浏览器打开页面后，检查右上角 GLB 状态徽章显示全部 **20 个零件（4 系 × 5 层）+ 立交天桥战盘** 已加载。

---

## 4. 当前进度

### 4.1 已完成
- **`beyblade-duel-3d`（本次迁移主项目，最后修改 2026-12-25）**：
  - 完成 `beyblade_duel_3d.html` 完整对战、3D 拆解混装工坊、音效与 FX 特效层。
  - 完成 4 张战盘（含立交天桥双层战盘 v2 的 `.glb` 加载及 `file://` 拦截时的程序化降级方案）。
  - 完成 4 系（`attack`、`defense`、`stamina`、`balance`）× 5 层共 20 个可互换零件 GLB + 4 个装配体 GLB + 早期 `gale` 原型 6 个 GLB + `sky_overpass_stadium.glb`（总计 31 个 GLB）。
  - 完成 3 套 Blender 工程、生成脚本及 7 张预览渲染图，以及本地静态服务器 `serve_game.js` 与 `start_game.bat`。
- **工作区其余子项目**：已在上表第 2.2 节客观记录，均处于已输出成品/文档/参考资料状态，不在本次迁移范围内。

### 4.2 正在进行（近期活跃）
- `beyblade-duel-3d` 3D 陀螺与双层立交天桥战盘持续迭代。

### 4.3 已知卡点与风险
1. **硬编码绝对路径（已修复）**：`blender_assets/scripts/` 下脚本已改为基于 `__file__` 的相对路径，并支持 `BEYBLADE_WORKSPACE` 环境变量覆盖。
2. **启动脚本平台绑定**：`serve_game.js` 使用 Windows `exec('start "" ...')` 自动打开浏览器，非 Windows 环境必须传入 `--no-open`。
3. **无 Git 版本历史**：项目尚未执行 `git init`，缺乏变更追踪与分支管理。

---

## 5. 下一步待办事项（按优先级）

- **P0（迁移后优先）**
  - 将 `blender_assets/scripts/*.py` 中的硬编码 `WORKSPACE` 改为基于 `__file__` 的相对路径解析（可支持环境变量覆盖）。
  - 在目标设备初始化 Git 仓库，添加 `.gitignore`（忽略 `*.blend1`、`*.zip`、`node_modules/` 等）。
  - 改进 `serve_game.js` 的跨平台浏览器打开逻辑（兼容 Windows / macOS / Linux）。
- **P1（结构整理与可维护性）**
  - 核查 `assets/models/gale/` 与 `blender_assets/gale_beyblade.blend` 是否已被 `balance/` 完全替代，决定归档或清理。
  - 将 `beyblade_duel_3d.html` 与 `build_sky_overpass_map.py` 共享的战盘几何常量抽离统一配置或增加一致性校验脚本；视后续迭代需要逐步拆分 4,994 行单文件代码。
- **P2（内容扩展）**
  - 为其余 3 张程序化战盘（双坑 8 字盘、六芒星堡垒盘、四叶风车盘）补充 Blender GLB 精模。

---

## 6. 重要约定与踩坑记录

- **禁止通过 `file://` 直接打开 HTML 期望加载 GLB**：浏览器会因 CORS 安全策略拦截 `fetch('./assets/models/...')`。请始终通过 `serve_game.js` 或任意 HTTP 服务访问；若被迫以 `file://` 打开，可点击页面顶部警告徽章手动多选 `.glb` 文件加载。
- **五层通用接口 Z 轴规范（4 系 20 零件跨系混装契约）**：
  - `05_Tip`：`0.0 .. 13.5 mm`
  - `04_WeightDisk`：`10.6 .. 15.4 mm`
  - `03_AttackRing`：`14.6 .. 21.8 mm`
  - `02_EnergyRing`：`20.4 .. 25.0 mm`
  - `01_Cap`：`18.0 .. 28.8 mm`（头部 `23.8..28.8` + 螺纹锁定杆 `18.0..24.4`）
- **立交天桥战盘坐标 1:1 同步**：`blender_assets/scripts/build_sky_overpass_map.py` 与 `beyblade_duel_3d.html` 共享完全一致的几何常量（`1 mm = 1.0 游戏单位`，`STADIUM_GLB_SCALE = 1000.0`，上下盘圆心 `C0=(0,-70)` / `C1=(24,148)`，上层 234° C 型马蹄弧 `-38° .. +196°`，上下坡道 Bezier 控制点）。修改战盘几何参数时必须两端同步更新。
- **Blender 备份文件**：`*.blend1` 是 Blender 保存时自动生成的备份文件，不纳入提交或打包。

---

## 7. `.agents/` 项目规则/技能与敏感文件检查结论

- **`.agents/` 规则与技能**：当前工作区不存在 `.agents/` 目录，无项目级自定义规则或技能。
- **敏感文件扫描**：已扫描工作区非数据集代码与配置，未检出 `.env`、私钥（`.pem`/`.key`/`id_rsa` 等）、凭证、Token 或硬编码密钥，且代码中无 `process.env` / `os.environ` / `os.getenv` 引用，因此**无需生成 `.env.example`**。
