# BBCF Pet

把 BlazBlue: Central Fiction 画面覆盖到顶层，点击穿透
**画面实时从正在运行的游戏里抓**

![screenshot](screenshot.png)

## 原理

1. 训练场景（`bg_training_2`）的贴图被改成纯绿色（见下方还原说明）
2. 每帧用 `StretchBlt` 把游戏窗口抓成 1280×720（半分辨率）
3. 把纯绿像素抠成透明（绿色通道 + alpha 置 0），直接送进分层窗口
4. 透明置顶窗口挂在屏幕底部，游戏窗口可以藏在其他窗口后面

用 PyInstaller 打包（pet.manifest 声明 PerMonitorV2 DPI，否则桌宠会被系统缩放糊掉）
重新打包命令：

`at
set PYTHONPATH=%~dp0_pkg
python -m PyInstaller --onefile --noconsole --name BBCFPet ^
  --manifest pet.manifest --distpath dist pet_live.py
`

## 食用

1. 启动 BBCF，设置关闭 HUD ，进入**训练模式**
2. 训练场景需要是纯绿背景（已帮你改好，改的是 `data/BG/main_cf/bg_training_2*.pac`
   原文件在 `bg_backup/`，双击 `restore_stage.bat` 可还原，还原后需重启游戏）
3. 管理员模式运行 **`BBCFPet.exe`**，屏幕底部出现画面
4. Alt+Tab 到你的工作窗口挡住游戏，再按 **`Ctrl+Shift+B`**
   程序把焦点切回游戏（按键才进游戏），同时把游戏压到最底层
5. 玩的时候按键就是游戏按键；要回去工作，点你的工作窗口即可

快捷键：`Ctrl+Shift+B` 抓取/释放游戏焦点 · `Ctrl+Shift+H` 隐藏/显示 · `Ctrl+Shift+Q` 退出

### 可选环境变量

| 变量 | 作用 |
| --- | --- |
| `PET_HUD=1` | 顶部血条 / 底部气槽还在游戏里时，把它们遮成透明 |
| `PET_HUD=0`（默认） | 游戏里已经关掉 HUD 时用，整帧全显示 |

## 已知限制

* 绿幕只抠“纯绿”，画面可能看起来怪怪的
  彻底解决需要把背景换成洋红/品红重新打包（`tools/pack_stage.py` 里改颜色即可）
* 需要游戏常驻运行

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

## 键盘没反应？

- 焦点切换用的是全局热键 Ctrl+Shift+B（程序会自己注册，不需要窗口在前台）。按了没反应时
  - 确认游戏和桌宠是**同一权限级别**：要么都普通启动，要么都以管理员启动
    如果 BBCF 是以管理员运行的，请右键 BBCFPet.exe → 以管理员身份运行
  - 程序目录下会写 pet_log.txt，里面有 hotkeys registered=True/False 和 rm=... focus=... fg=... 记录
  - 如果日志里 ocus=False，基本就是权限不一致（见第一条）
