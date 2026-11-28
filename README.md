# 流光圣诞树 · Windows 动态壁纸

银白色密集粒子、细螺旋灯带、粒子五角星和多层底部光环组成圣诞树。平时有彩色流星从夜空划过。每隔 30 秒自动播放一次许愿场景。「Make a wish」字幕弹出时，左右两簇烟花同时绽放，随后四簇彩色烟花错开展开。牡丹形、垂柳形和环形都会留下闪烁的粒子。也可以手动触发许愿，下一次自动播放从本次重新计时。展开相册时，树会散开成一团星光，照片会从其中浮出来。

底座用五重银蓝和淡紫光环托住树身，亮点沿环流动，环内有细碎的星尘和贴地柔光。

树身由分层的银蓝微粒勾出枝缘和锥形轮廓。细线沿枝层盘旋，零星的淡紫与香槟金亮点在枝间闪烁。

夜空左侧是接近水平的淡青与紫色光带，中间保留深色夜空，右侧的翡翠绿光幕向下探出折角，再斜向右上卷起。紫粉在上、深蓝在下，动态褶皱沿参考图的光带角度流动。湖面跟随天空的光幕，把倒影揉进几层细水纹。低矮远山在地平线渐渐消隐，两侧有带冰蓝切面的岸边岩峰。

![极光雪山湖面的圣诞树与点亮过程](preview.jpg)

在 2560 × 1440 显示器上，默认画质直接使用原生分辨率。用原始大小查看 [1440p 清晰度预览](preview-1440p.png)，可看到星星边缘和灯带细节。预览窗口最大化后，画面会按新的窗口尺寸重新绘制。

启动时，冰蓝雪花长出六条晶枝，在空中停留，枝端闪着紫蓝与白色微光。接着晶枝从外向内分批散开，粒子左右轻摆，像飘雪一样先后落在湖面的不同位置。先到的粒子触发水面光纹，接续从树底沿螺旋逐层点亮圣诞树。光点到达树顶时，五角星亮起，湖面上方浮现「May you always be beautiful and happy」。每隔 **1 分钟**重播一次，单次约 6 秒。[查看点亮、极光和湖面倒影演示](light-up.gif)。演示只截取启动后的片段。

## 启动

1. 在 GitHub 仓库点 **Code → Download ZIP**，解压并进入项目文件夹。建议使用 Windows 10 或 11 和 64 位 Python 3.11。
2. 双击 `Preview.cmd` 先看效果。基础依赖缺失时，启动器会在项目目录内创建 Python 环境并下载依赖。
3. 把自己的照片放入 `photos`，关闭再启动。支持 JPG、JPEG、PNG、WebP 和 BMP，按文件名排序。空目录会显示五张示例插画，方便直接试手势和快捷键。
4. 双击 `Start-Wallpaper.cmd` 将动画放到主显示器的桌面图标下方。程序使用 Explorer 的桌面窗口层。找不到这一层时会打开预览窗口。使用 **Ctrl+Alt+Q** 退出壁纸进程，恢复系统原有背景。程序无需管理员权限。

## 背景音乐

预览和桌面模式都支持本地背景音乐。把你有权使用的 MP4 音频放到 `music/background.mp4`，启动时会自动播放。也可以通过 `--music` 指定 MP4 或 PCM WAV 文件。

预览窗口按 **M** 开关音乐，标题栏会显示当前状态。桌面壁纸模式用 **Ctrl+Alt+M**，如果被占用，程序会尝试 **Ctrl+Alt+Shift+M**，启动窗口会显示已注册的组合键。音乐重新开启时从头播放，使用 `--mute` 静音启动后也可以随时开启。

更换音乐时可替换 `music/background.mp4`，或用 `--music "D:\音乐\雪夜.mp4"` 直接指定文件。自定义 MP4 会调用 FFmpeg 提取其第一条音轨。如果系统没有 FFmpeg，可以在 Python 环境执行 `python -m pip install imageio-ffmpeg`，或通过 `--music` 直接指定 PCM WAV。用 `--mute` 静音启动。

## 手势与按键

首次使用手势时，双击 `Setup-Gestures.cmd`。等待它显示 `Gestures are ready`，再重新运行 `Preview.cmd`。预览左下角会显示摄像头状态和识别到的手势。安装需要联网下载 MediaPipe 和官方手部模型。摄像头帧、手势推理和照片都在本机处理。把单手放在画面中央，让指尖和手腕都入镜。手占满画面或被裁掉时，稍微后退。做出手势后稍停一下。识别会确认多帧手指关节点。短暂漏检时，会优先在原来的手部区域找回追踪。捏合时，让拇指和食指的指尖在掌外轻碰。握拳时，把四指收回掌心。握拳和捏合未分清时会等待确认。持续保持捏合或 V 只会触发一次。查看下一张时，先放松约 0.2 秒，再做一次捏合或 V。

张手后，树身的星粒从上往下错开散离，沿弧线展开在照片周围。握拳后，照片淡出，粒子回流聚回树形。

| 操作 | 摄像头手势 | 预览窗口 | 桌面壁纸 |
| --- | --- | --- | --- |
| 展开相册 | 张开手掌 | 空格 | Ctrl+Alt+G |
| 直接打开或放大照片 | 比 V（只伸食指、中指），或捏合拇指和食指 | Enter | Ctrl+Alt+Enter |
| 放大时看下一张 | 手势放松后，再比 V 或捏合 | Enter | Ctrl+Alt+Enter |
| 上一张或下一张 |  | 左、右方向键 | Ctrl+Alt+← / → |
| 回到圣诞树 | 握拳 | T | Ctrl+Alt+T |
| 触发一组许愿流星 |  | W | Ctrl+Alt+W |
| 退出 |  | Esc | Ctrl+Alt+Q |

如果退出快捷键被占用，切到壁纸的命令窗口，按 **Ctrl+C** 结束壁纸进程。

若摄像头打不开，检查 Windows 的摄像头隐私设置中是否允许桌面应用访问摄像头。也可以关闭正在使用摄像头的其他应用，或尝试以下参数。

```powershell
.\Preview.cmd --camera 1
.\Start-Wallpaper.cmd --quality low
.\Start-Wallpaper.cmd --no-camera
.\Start-Wallpaper.cmd --photos "D:\我的照片"
.\Start-Wallpaper.cmd --light-interval 45
.\Run.cmd --check-gestures
```

`--quality` 支持 `low`、`normal` 和 `high`。默认 `normal` 按窗口实际像素渲染，亮点逐像素绘制，背景保留柔光。16:9 屏幕下，`low` 最高约 854 × 480，`normal` 最高 2560 × 1440，`high` 最高 3840 × 2160。默认动画目标为最高 30 帧/秒，实际帧率取决于电脑。

`--light-interval` 设置两次点亮之间的秒数，默认 60。设置为 0 时，圣诞树保持常亮和旋转。

如果 Python 依赖安装成功、官方模型下载失败，可以从 [Google 官方地址](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) 下载 `hand_landmarker.task`，放到与 `wallpaper.py` 同级的目录，再启动程序。摄像头不可用时仍可使用键盘。

## 参考项目

- [ZekangLi-Zico/Christmas-Tree](https://github.com/ZekangLi-Zico/Christmas-Tree) · Python/Pygame 旋转粒子树和螺旋灯带。仓库公开源码，未标注许可证。
- [timotechnology/christmas-tree](https://github.com/timotechnology/christmas-tree) · Three.js/MediaPipe 手势模式和照片聚焦效果。
- [kinivi/hand-gesture-recognition-mediapipe](https://github.com/kinivi/hand-gesture-recognition-mediapipe) · Python/MediaPipe 手部关键点识别示例。
- [Francesco149/weebp](https://github.com/Francesco149/weebp) · Windows 动态壁纸窗口方案。
- [TheWind-upBird/christmas-memory](https://github.com/TheWind-upBird/christmas-memory) · 浪漫的粒子动画和照片相册表现。
- [evoluteur/snowflake-grower](https://github.com/evoluteur/snowflake-grower) 的六向冰晶生长为点亮前的雪晶动画提供参考。
- [killian-dv/particles-morphing-threejs](https://github.com/killian-dv/particles-morphing-threejs) 的粒子错峰插值为相册切换提供参考。
- [NewKrok/three-particles](https://github.com/NewKrok/three-particles) 的光带宽度、透明度沿轨迹渐变，为点亮动画的拖尾提供参考。
- [JustPlayinger/starlit-christmas](https://github.com/JustPlayinger/starlit-christmas) · 星光粒子与飘雪效果。

本项目使用 Pillow、NumPy 和 Win32 原生窗口独立实现画面，使用 OpenCV 和 MediaPipe 完成可选的摄像头输入。
