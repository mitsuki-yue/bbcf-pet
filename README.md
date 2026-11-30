# BBCF 桌宠（采集版）

把《BlazBlue: Central Fiction》做成桌面宠物：透明、置顶、点击穿透，桌面上只有角色，
没有地图和 UI。画面是**实时从正在运行的游戏里抓的**，所以帧数、动作、判定、特效都是游戏原生。

![screenshot](screenshot.png)

## 原理

1. 训练场景（`bg_training_2`）的贴图被改成纯色（绿 / 洋红 / 青，见下方变体），
   原版文件备份在游戏目录的 `.orig`；
2. 每帧用 `StretchBlt` 把游戏窗口直接抓进分层窗口的 DIB（全屏 2560×1440）；
3. 用「纯色解混」抠图：假设像素 = alpha×角色 + (1-alpha)×底色，按颜色过曝程度反推
   alpha，再把混进去的底色减掉（影子、边缘会还原成真实颜色，不会发绿/发洋红）；
4. 透明置顶窗口铺满屏幕，游戏窗口藏在其他窗口后面也能被实时抓取。

性能：全屏 1:1 约 60fps（4~6 线程分行抠图 + 零拷贝呈现）。

## 使用

1. 启动 BBCF，进入**训练模式**：1P Izanami，2P Noel（或你想要的任意两人）；
2. 训练场景需要是纯色底（已提供安装脚本，见下）；
3. 双击 **`BBCFPet.exe`**；
4. 用浏览器等窗口挡住游戏，按 **`Ctrl+Shift+B`** 把键盘焦点切到游戏；
5. 玩的时候按键就是游戏按键。

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl+Shift+B` | 把键盘焦点切到游戏（再按一次释放标记） |
| `Ctrl+Shift+F` | 全屏 / 窗口模式切换（不用重启） |
| `Ctrl+Shift+H` | 隐藏 / 显示桌宠 |
| `Ctrl+Shift+Q` | 退出 |

## 配置文件 `pet_config.txt`

放在 `BBCFPet.exe` 旁边，改完重启桌宠生效（环境变量 `PET_*` 优先级更高）：

```ini
fullscreen=1   # 1 = 全屏 1:1；0 = 屏幕底部 1280x720 小窗
scale=1.0      # 全屏内部渲染比例：0.85 / 0.75 更省性能，画面略糊
fps=60         # 目标帧率，机器吃力可以设 50
vsync=0        # 1 = DwmFlush 对齐桌面合成，画面更顺
key=auto       # auto / green / magenta / cyan
hud=0          # 1 = 遮掉顶部血条和底部气槽
```

## 性能说明

- **只允许运行一个桌宠**：重复运行会各跑一份、帧率直接减半（新版本会检测并提示）。
- `pet_log.txt` 每秒记录 `fps 60.0 work 10.2ms`，`work` 是每帧实际耗时，正常 9~12ms；
  持续超过 15ms 就会掉帧。
- 掉帧时按顺序尝试：`scale=0.85` → `fps=50` → `vsync=1`。

## 训练场景变体（绿 / 洋红 / 青）

`stage_mod/` 里带了三种纯色 pac，装完都要**重启 BBCF** 才生效：

| 底色 | 安装 | 启动 | 特点 |
| --- | --- | --- | --- |
| 绿 | `install_stage.bat` | 双击 `BBCFPet.exe`（默认） | 绿色特效会被解混成灰色 |
| 洋红 | `install_magenta.bat` | `run_magenta.bat` | 紫色/紫罗兰会被抠掉一部分（Izanami 慎用） |
| 青 | `install_cyan.bat` | `run_cyan.bat` | 绿色特效保留最好，对紫色/红色安全 |

想还原原版场景：`restore_stage.bat`（需要 `.orig` 备份；没有的话用 Steam「验证游戏文件完整性」）。

## 已知限制

- 游戏窗口被其它窗口挡住才能看到干净的桌宠效果；游戏窗口露出来的地方会直接显示游戏画面。
- 纯色解混对「同色系」的特效不友好：绿底会把绿色特效变成灰色，洋红底会吃紫色。
- 需要游戏常驻运行，并且窗口标题包含 `BLAZBLUE`。

## 目录

```
bbcf-pet/
  pet_live.py        主程序（抓帧 + 解混抠图 + 透明窗口 + 焦点切换）
  overlay.py         透明置顶分层窗口
  pet_config.txt     配置
  run_live.bat       源码版启动（需要 Python）
  install_*.bat      安装训练场景变体
  run_*.bat          按变体启动
  restore_stage.bat  还原原始场景
  stage_mod/         三种纯色场景 pac
  tools/             拆包/打包、截图、上传等工具
  dist/BBCFPet.exe   打包好的单文件版本
```

## 打包

```bat
set PYTHONPATH=%~dp0_pkg
python -m PyInstaller --onefile --noconsole --name BBCFPet ^
  --manifest pet.manifest --distpath dist pet_live.py
```
