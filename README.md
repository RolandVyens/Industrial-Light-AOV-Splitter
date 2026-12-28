# Industrial Light AOV Splitter / 工业化灯光AOV创建器

### 更细化的灯光aov，工业化灯光AOV创建器

### Materialized light group auto builder for blender
======================

<img width="432" height="397" alt="Industrial Light AOV Splitter panel with Current Layer and All View Layers controls" src="misc/light-aov-splitter-panel.png" />

**插件面板位置：属性面板→视图层**

**Plugin panel location: Properties Panel→View Layer**

Install on [blender extensions](https://extensions.blender.org/add-ons/industrial-light-aov-splitter/)

recommended to use with [Industrial AOV Connector](https://github.com/RolandVyens/Industrial-AOV-Connector)

======================

目前支持4.1 - 5.2 Supports blender 4.1 - 5.2 by now (2026.05.18)

通过无感的方式，自动给符合条件的灯创建灯光组，把灯光分离成diffuse, specular, transmission, volume四个通道(如diffuse_env, specular_env...)，以取得与行业接轨的可控性（合成软件内）。也可一键给场景内的世界环境和发光物体打上灯光组。

Separate the light groups into four channels: diffuse, specular, transmission, and volume (e.g., diffuse_env, specular_env...) with one click, to achieve industry-standard controllability during the compositing stage. Also can automatically give light groups to world and emissive objects.

**配套 Nuke 自动重组脚本：[Auto Light Shuffle](https://github.com/RolandVyens/auto-light-shuffle)**

**Companion Nuke auto-shuffle-combine script: [Auto Light Shuffle](https://github.com/RolandVyens/auto-light-shuffle)**

join our [discord](https://discord.gg/wGzAAQSMce)

---
**Update Log:**

2026.12.29 · 1.1.0

- Run AOV creation, emission assignment, preview and cleanup on the current layer or all View Layers in one click.
- Reuse shared lights across layers and respect nested collection exclusions.

2026.05.18: version 1.0.2

- support blender 5.2
- improve Principled BSDF emissive object detection for cross-version compatibility

2025.11.30: version 1.0.0

- reconstructed all code and logic for future proof and more robust performance
- support blender 5.0

2025.3.24: version 0.6.0

- fix some bug
- add more debug output for render script
- added button for auto assign light group to emissive objects and world environment
- added simple light group assign
- update nuke script, now you can create light group aov tree from any node

---

### HOW TO USE:

1. Put lights in collections whose names start with `lgt_`. Use letters and numbers for light names. Lights with suffixes such as `.001` share the same base group.
2. Open **Properties → View Layer → Industrial Light AOV Splitter**. Choose **Current Layer** or **All View Layers**. The latter includes layers disabled for rendering and respects each layer's collection exclusions.
3. Click **Advanced AOVs** to split lights by channel, or **Simple AOVs** for one group per base name. Shared lights are split once. If lights disappear in a large scene, enable **Large Scale Mode** and run **Advanced AOVs** again.
4. **Assign Emission** handles the world and emissive objects. Use **Test Lights** to preview the splits and **Restore Test** to restore viewport visibility.
5. **Restore / Clean** removes generated groups in the chosen layers. A split light stays in the scene while another layer uses it.

---

### 使用方法

1. 将灯光放在名称以 `lgt_` 开头的集合中。灯名建议只用字母和数字。带 `.001` 等后缀的同名灯会共用灯光组。
2. 打开 **属性 → 视图层 → Industrial Light AOV Splitter**。左列 **Current Layer** 只处理当前层，右列 **All View Layers** 处理当前场景的全部视图层，包括未启用渲染的层，并遵循各层的集合排除设置。
3. 点击右列 **Advanced AOVs** 即可一键为所有层拆分灯光通道，共用灯只拆一次。只需普通灯光组时点击 **Simple AOVs**。大场景出现丢灯时，勾选 **Large Scale Mode** 后重新执行 **Advanced AOVs**。
4. **Assign Emission** 为世界环境和发光物体分配灯光组。用 **Test Lights** 预览拆分效果，再用 **Restore Test** 恢复视口可见性。
5. **Restore / Clean** 清理所选范围内生成的灯光组。其他层仍在使用的拆分灯会保留。

---

### [Fr. document](https://github.com/RolandVyens/Industrial-Light-AOV-Splitter/blob/main/misc/Industrial_Light_AOV_slitter_manual_French.pdf)

---

### Nuke auto shuffle script installation

The companion Nuke script is now maintained separately as **[Auto Light Shuffle](https://github.com/RolandVyens/auto-light-shuffle)**.

- **Latest script and installation instructions:** [Auto Light Shuffle README](https://github.com/RolandVyens/auto-light-shuffle#installation)
- **Official guide:** [Auto Light Shuffle](https://cgweave.com/en/auto-light-shuffle/)

The current version uses both `nuke_blender_autoaov.py` and `settings_default.py`. Follow the new repository's README for installation, usage, and configuration instead of the legacy single-file download from this repository.

---

### Nuke自动shuffle脚本安装

配套 Nuke 脚本现已作为 **[Auto Light Shuffle](https://github.com/RolandVyens/auto-light-shuffle)** 独立维护。

- **最新版脚本与安装说明：** [Auto Light Shuffle README](https://github.com/RolandVyens/auto-light-shuffle#installation)
- **官网指南：** [Auto Light Shuffle](https://cgweave.com/zh/auto-light-shuffle/)

当前版本需要同时安装 `nuke_blender_autoaov.py` 和 `settings_default.py`。请按新版仓库 README 中的说明安装、使用和配置，不再使用本仓库旧版的单文件下载与安装步骤。
