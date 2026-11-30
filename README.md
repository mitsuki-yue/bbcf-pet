# BBCF 桌宠（采集版）

把《BlazBlue: Central Fiction》做成桌面宠物：透明、置顶、点击穿透，桌面上只有角色，
没有地图和 UI。画面是**实时从正在运行的游戏里抓的**，所以帧数、动作、判定、特效都是游戏原生。

![screenshot](screenshot.jpg)

## 原理

1. 训练场景（`bg_training_2`）的贴图被改成纯绿色（见下方还原说明）；
2. 每帧用 `StretchBlt` 把游戏窗口抓成 1280×720（半分辨率）；
3. 用「绿幕解混」抠图：假设像素 = alpha*角色 + (1-alpha)*纯绿，按绿色过曝程度反推 alpha，再把混进去的绿色减掉（连影子和边缘的绿色都会还原成真实颜色），直接送进分层窗口；
4. 透明置顶窗口挂在屏幕底部，游戏窗口可以藏在其他窗口后面。

性能：60fps（实测 59~60）。


## 可执行文件（换电脑直接用）

dist/ 里是打包好的 64 位 Windows 程序，不需要装 Python：

`
dist/
  BBCFPet.exe           桌宠主程序（单文件，~19 MB）
  install_stage.bat     安装绿色训练场景（自动找 Steam 里的 BBCF）
  restore_stage.bat     还原训练场景
  stage_tool.ps1        install/restore 的实现
  stage_mod/            绿色场景 pac
  README.txt            简版说明
`

也可以直接到 **Releases** 下载 BBCF-Pet-portable.zip（和 dist/ 内容一样），拷到别的电脑解压后：

1. 双击 install_stage.bat 一次（会备份原贴图为 .orig），重启 BBCF；
2. 进训练模式（1P Izanami / 2P Noel），关掉 HUD 更干净；
3. 双击 BBCFPet.exe，Alt+Tab 挡住游戏，Ctrl+Shift+B 抓焦点。

用 PyInstaller 打包（pet.manifest 声明 PerMonitorV2 DPI，否则桌宠会被系统缩放糊掉）。
重新打包命令：

`at
set PYTHONPATH=%~dp0_pkg
python -m PyInstaller --onefile --noconsole --name BBCFPet ^
  --manifest pet.manifest --distpath dist pet_live.py
`

## 使用

1. 启动 BBCF，进入**训练模式**：1P 选 Izanami，2P 选 Noel（木桩）。
2. 训练场景需要是纯绿背景（已帮你改好，改的是 `data/BG/main_cf/bg_training_2*.pac`，
   原文件在 `bg_backup/`，双击 `restore_stage.bat` 可还原，还原后需重启游戏）。
3. 双击 **`run_live.bat`**，屏幕底部出现透明桌宠。
4. Alt+Tab 到你的工作窗口挡住游戏，再按 **`Ctrl+Shift+B`**：
   程序把焦点切回游戏（按键才进游戏），同时把游戏压到最底层。
5. 玩的时候按键就是游戏按键；要回去工作，点你的工作窗口即可。

快捷键：`Ctrl+Shift+B` 抓取/释放游戏焦点 · `Ctrl+Shift+H` 隐藏/显示 · `Ctrl+Shift+Q` 退出。

### 可选环境变量

| 变量 | 作用 |
| --- | --- |
| `PET_HUD=1` | 顶部血条 / 底部气槽还在游戏里时，把它们遮成透明 |
| `PET_HUD=0`（默认） | 游戏里已经关掉 HUD 时用，整帧全显示 |

## 已知限制

* 绿幕只抠“纯绿”，Izanami 的**绿色能量特效**会被一起抠掉（看起来缺一块）；
  彻底解决需要把背景换成洋红/品红重新打包（`tools/pack_stage.py` 里改颜色即可）。
* 需要游戏常驻运行，并且被其他窗口挡住；游戏在前台时桌宠会被游戏盖住。
* 游戏窗口被切到后台/最小化时，抓帧可能变慢。

## 目录

```
bbcf-pet/
  pet_live.py        采集版主程序（抓帧 + 绿幕 + 透明窗口 + 焦点切换）
  overlay.py         透明置顶分层窗口（Win32）
  run_live.bat       启动
  restore_stage.bat  还原训练场景贴图
  bg_backup/         训练场景原始 pac 备份
  tools/
    pack_stage.py    把训练场景贴图打成纯色 pac
    bbcf.py          BBCF pac 解析
    extract_live.py  调试：抓一帧游戏画面
    shot.py          调试：截屏
```

## 快捷键 / 键盘没反应？

- 焦点切换用的是全局热键 Ctrl+Shift+B（程序会自己注册，不需要窗口在前台）。按了没反应时：
  - 确认游戏和桌宠是**同一权限级别**：要么都普通启动，要么都以管理员启动。
    如果 BBCF 是以管理员运行的，请右键 BBCFPet.exe → 以管理员身份运行；
  - 程序目录下会写 pet_log.txt，里面有 hotkeys registered=True/False 和 rm=... focus=... fg=... 记录，
    可以把最后几行发给我定位；
  - 如果日志里 ocus=False，基本就是权限不一致（见第一条）。

### 背景颜色变体（绿 / 洋红 / 青）

默认绿底。想比较不同底色（stage_mod/ 里已经带了三种 pac）：

| 底色 | 安装 | 启动 | 特点 |
| --- | --- | --- | --- |
| 绿 | install_stage.bat | 直接双击 BBCFPet.exe | 默认；绿色特效会被解混成灰色 |
| 洋红 | install_magenta.bat | 
un_magenta.bat | 紫色/紫罗兰色会被抠掉一部分（Izanami 慎用） |
| 青 | install_cyan.bat | 
un_cyan.bat | 绿色特效保留最好，对紫色/红色安全 |

装完都要**重启 BBCF** 才生效。程序用环境变量 PET_KEY=green|magenta|cyan 选择对应的抠像公式，

un_*.bat 里已经设置好；直接双击 BBCFPet.exe 默认是 green。

### 全屏 1:1 模式（默认）

桌宠现在默认铺满整个屏幕、和游戏 1:1（不再缩放到 1280×720），角色在版边也不会被窗口边缘切掉。
代价是像素量变成 4 倍，帧率约 30fps。

想要之前的 60fps 小窗模式：

`at
set PET_FULLSCREEN=0
BBCFPet.exe
`

### 配置文件 pet_config.txt

放在 BBCFPet.exe 旁边，改完重启桌宠生效：

`ini
fullscreen=1   # 1=全屏 1:1（60fps），0=屏幕底部 1280x720 小窗
key=auto       # auto / green / magenta / cyan（auto 自动识别底色）
hud=0          # 1=遮掉顶部血条和底部气槽
`

运行时也可以按 **Ctrl+Shift+F** 直接切全屏/窗口模式（不用重启）。

