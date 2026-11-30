# BBCF Pet

把 BlazBlue: Central Fiction 画面覆盖到窗口上置顶、点击穿透
**画面实时从正在运行的游戏里抓**

![screenshot](screenshot.png)

## 原理

1. 训练场景（`bg_training_2`）的贴图被改成纯绿色（见下方还原说明）
2. 每帧用 `StretchBlt` 把游戏窗口抓成 1280×720（半分辨率）
3. 用「绿幕解混」抠图：假设像素 = alpha*角色 + (1-alpha)*纯绿，按绿色过曝程度反推 alpha，再把混进去的绿色减掉（连影子和边缘的绿色都会还原成真实颜色），直接送进分层窗口
4. 透明置顶窗口挂在屏幕底部，游戏窗口可以藏在其他窗口后面

用 PyInstaller 打包（pet.manifest 声明 PerMonitorV2 DPI，否则桌宠会被系统缩放糊掉）
重新打包命令：

`at
set PYTHONPATH=%~dp0_pkg
python -m PyInstaller --onefile --noconsole --name BBCFPet ^
  --manifest pet.manifest --distpath dist pet_live.py
`

## 食用

1. 双击 **`install_*.bat`** 启动 BBCF，进入**训练模式**
   原文件在 `bg_backup/`，双击 `restore_stage.bat` 可还原，还原后需重启游戏
2. 双击 **`BBCFPet.exe`**
3. Alt+Tab 到你的工作窗口挡住游戏，再按一次 **`Ctrl+Shift+B`**
   程序把焦点切回游戏（按键才进游戏），如果点击了屏幕切换焦点如浏览器等，需要再按一次 **`Ctrl+Shift+B`** 快捷键

快捷键：`Ctrl+Shift+B` 抓取/释放游戏焦点 · `Ctrl+Shift+H` 隐藏/显示 · `Ctrl+Shift+Q` 退出
另外 `Ctrl+Shift+F` 可以一键切换全屏和窗口模式

### 可选环境变量

| 变量 | 作用 |
| --- | --- |
| `PET_HUD=1` | 顶部血条 / 底部气槽还在游戏里时，把它们遮成透明 |
| `PET_HUD=0`（默认） | 游戏里已经关掉 HUD 时用，整帧全显示 |

## 已知限制

* 需要游戏常驻后台运行
* 某些颜色丢失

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

- 焦点切换用的是全局热键 Ctrl+Shift+B（程序会自己注册，不需要窗口在前台）。按了没反应时
  - 确认游戏和桌宠是**同一权限级别**：要么都普通启动，要么都以管理员启动
    如果 BBCF 是以管理员运行的，请右键 BBCFPet.exe → 以管理员身份运行
  - 程序目录下会写 pet_log.txt，里面有 hotkeys registered=True/False 和 rm=... focus=... fg=... 记录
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
代价是像素量变成 4 倍，帧率约 30fps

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

运行时也可以按 **Ctrl+Shift+F** 直接切全屏/窗口模式（不用重启）

