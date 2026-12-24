# Leonida Link

[English](README.md) | 简体中文

Leonida Link 把 LG webOS 电视上显示的 **GTA VI** 游戏内 2D 地图，和浏览器里的
[GTABase](https://www.gtabase.com/gta-6/map/) 在线地图连起来，两个方向都能用：

- **游戏 → GTABase**：在游戏里打开 2D 地图后，点一下按钮（或按 `Alt+Shift+L`），程序会从当前电视画面认出地图光标的位置，并把 GTABase 标签页移动到那里。
- **GTABase → 游戏**：在 GTABase 上选好目的地，程序会盯着电视画面，认出你正在看地图的哪一块，再用电视上的叠层提示你往哪个方向移动地图光标。

所有图像匹配都用 OpenCV 在本机完成，参考数据来自 [gtadb.org](https://github.com/rolux/gtadb.org) 以 CC BY 4.0 发布的游戏内地图瓦片。

> 本项目为非官方的粉丝作品，与 Rockstar Games、Take-Two 及 GTABase 均无关联。地图瓦片在首次使用时从 gtadb.org 的 Git 仓库拉取并缓存在本地。

## 预览

[![Leonida Link 预览视频](https://img.youtube.com/vi/t-OP3DloJZQ/hqdefault.jpg)](https://youtube.com/shorts/t-OP3DloJZQ)

点击缩略图即可在 YouTube 观看视频。

## 功能

- **电视引导**（`desktop/tv_guide.py`）：通过 [PicCap](https://github.com/TBSniller/piccap) 接收 LG webOS 电视的 HDMI 画面，识别 2D 地图界面，定位地图光标并引导你前往目标。
- **浏览器扩展**（`desktop/browser-extension/`）：浏览器端的核心组件，Chrome / Edge 扩展。把已绑定的 GTABase 标签页移动到你在游戏中的位置；按住 Shift 点击地图、或点击 GTABase 的地点图标，就能把目标发送到电视。
- **webOS 叠层**（`desktop/webos-overlay/`）：透明应用，在游戏画面上叠加目标图标和方向提示，通过 Homebrew Channel 安装。
- **地图定位**（`desktop/matcher.py`）：用 SIFT 特征匹配和 MAGSAC 单应性估计，把电视画面对齐到地图瓦片索引，算出光标所在的游戏坐标。
- 界面支持中文和英文。

## 环境要求

| 组件 | 用途 |
| --- | --- |
| Python 3.9 及以上 | 电视引导和建立索引 |
| Git，能访问 GitHub | 首次建立索引（之后瓦片会缓存） |
| Chrome 或 Edge | 浏览器扩展 |
| 已 root 的 LG webOS 电视，装有 [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel) 和 [PicCap](https://github.com/TBSniller/piccap) | 电视画面和叠层 |

电脑和电视需要连在同一个局域网。

## 安装

```bash
git clone https://github.com/Yuke-hd/Leonida-Link.git
cd Leonida-Link
python3 -m venv .venv
source .venv/bin/activate
pip install -r desktop/tv-requirements.txt
```

### 建立地图索引

电视引导需要 `.map-cache/` 下的参考索引。首次运行前先建立一次：

```bash
python desktop/matcher.py
```

默认会按 gtadb.org 建议的方式，把 [gtadb.org](https://github.com/rolux/gtadb.org) 仓库中第 3、4 级缩放的瓦片浅克隆、稀疏检出到 `.map-cache/gtadb`（约 30 MB），不会从任何网站抓取瓦片；然后生成 `.map-cache/z3.npz` 和 `.map-cache/z4.npz`。用 `--update` 拉取最新瓦片并重建索引，用 `--zoom 3`（可重复）只建立指定级别，用 `--cache DIR` 指定其他缓存目录。

## 使用方法

以下命令都在仓库根目录、激活虚拟环境后运行。

### 1. 安装浏览器扩展

浏览器扩展负责把浏览器里的 GTABase 地图和电脑上的电视引导连起来，请最先安装：

1. 打开 `chrome://extensions`（或 `edge://extensions`），开启**开发者模式**。
2. 从 [Releases](https://github.com/Yuke-hd/Leonida-Link/releases) 下载 `leonida-link-extension-vX.Y.Z.zip` 并解压（也可以直接用克隆下来的 `desktop/browser-extension`）。
3. 点击**加载已解压的扩展程序**，选择解压后的文件夹。Chrome 请求访问 `127.0.0.1` 和 `www.gtabase.com` 时请允许。
4. 打开 [GTABase 地图](https://www.gtabase.com/gta-6/map/)，点击扩展图标，绑定这个标签页（点页面上的 **📍 定位** 按钮也会绑定）。

同一时间只绑定一个地图页，绑定新页后旧页会自动解绑。已绑定的页刷新后仍保持绑定。

扩展弹窗会显示地图标签页和电视引导的状态，并提供电视引导设置页的入口。

更新扩展文件后，在 `chrome://extensions` 里点击扩展的重新加载按钮，再刷新 GTABase 页面。

### 2. 设置电视

#### 安装叠层应用

电视引导通过 webOS 透明叠层应用，把目标和方向提示直接画在游戏画面上。叠层发布在 GitHub 上，只需安装一次：

1. 在电视上打开 **Homebrew Channel**，选择右上角的齿轮图标进入 **Settings**。
2. 在 **Repositories** 下选择 **Add repository**，输入 `https://yuke-hd.github.io/Leonida-Link/apps.json`。webosbrew 自带的默认仓库开或关都可以，Leonida Link 不依赖它们。
3. 返回应用列表，就能看到 **Leonida Link**（`io.github.yuke-hd.leonidalink`），选中后选择 **Install**。以后的新版本也会出现在这里。

<p>
  <img src="docs/images/homebrew-settings.png" alt="添加了 Leonida Link 仓库的 Homebrew Channel 设置页" width="49%">
  <img src="docs/images/homebrew-apps.png" alt="Homebrew Channel 应用列表中的 Leonida Link" width="49%">
</p>

也可以从 [Releases](https://github.com/Yuke-hd/Leonida-Link/releases) 下载 `.ipk`，用 `ares-install` 或 Homebrew Channel 安装。

安装包里不含任何电脑地址：电视引导打开叠层时会把自己的地址传过去，叠层会记住它，之后在电视上手动打开也能用。

#### 配置 PicCap

PicCap 负责把电视画面发送到电脑。在电视上打开 **PicCap**，进入 **Settings** 标签页，按下表设置：

| 设置项 | 值 |
| --- | --- |
| Local socket | 关闭 |
| Address | 电脑的局域网 IPv4 地址（即 `tv_guide.py` 启动时打印的 *PicCap receive address*） |
| Port | `19400` |
| Hyperion priority | `150`（默认值） |
| Resolution | 选 **Manual**，Width `640`，Height `360`（Leonida Link 开发和测试使用的分辨率） |
| Maximal FPS | `5`（电视引导每秒最多识别几帧，设得更高只会增加负担） |
| Video / Graphical capture backend | **Automatic detection** |
| VSync | 开启 |
| NV12 | 关闭 |
| Autostart | 可选：开启后电视开机就自动开始采集 |

<img src="docs/images/piccap-settings.png" alt="PicCap 服务设置" width="560">

选择 **Save** 保存，然后到 **Service** 标签页选择 **Start**。电脑上的电视引导运行时，底部状态栏会显示 `Receiver: Connected`，服务状态显示 **Capturing**。

<img src="docs/images/piccap-service.png" alt="PicCap 正在采集，接收端已连接" width="560">

### 3. 运行电视引导

1. 确认电视上的 PicCap 正在采集（见第 2 节）。
2. 启动电视引导：

   ```bash
   python desktop/tv_guide.py --tv <电视IP>
   ```

   第一次运行时电视会请求授权，见下面的「与电视配对」。
3. **GTABase → 游戏。** 在已绑定的 GTABase 地图上选择目标：按住 **Shift** 点击目标，或直接点击 GTABase 的地点图标。也可以把 GTABase 的位置分享链接粘贴到设置页面 `http://127.0.0.1:8766`，点击**发送到电视**。
4. 在游戏里打开 2D 地图。地图界面出现时叠层会自动打开，一直提示光标该往哪儿移动，直到足够接近、可以设置导航点；离开地图几秒后叠层自动关闭。

**游戏 → GTABase。** 在游戏里打开 2D 地图后，用以下任一方式触发。程序会识别当前电视画面，把已绑定的 GTABase 标签页移动到地图光标所在的位置（没有绑定的标签页时会新开一个地图页）：

- 点击 GTABase 地图页右下角的浮动按钮 **📍 定位**。任何地图页加载后都会自动出现这个按钮；在哪一页点击，就会把那一页设为绑定页并跳到对应位置。按钮可以拖动到任意位置，位置在所有地图页和刷新后都会保留；
- 在扩展弹窗里点击**在 GTABase 上定位游戏内位置**；
- 按 `Alt+Shift+L`（可在 `chrome://extensions/shortcuts` 修改）；
- 在设置页面 `http://127.0.0.1:8766` 上点击同名按钮。

| 参数 | 说明 |
| --- | --- |
| `--tv IP` | LG 电视的 IPv4 地址（必填） |
| `--address IP` | 电脑接收 PicCap 画面的局域网 IPv4 地址（默认自动检测） |
| `--capture-port N` | PicCap 接收端口（默认 `19400`） |

#### 与电视配对

电视引导通过电视的 webOS 控制接口打开和关闭叠层应用，需要先配对一次：

1. 启动 `tv_guide.py`。30 秒内电视会弹出提示，询问是否允许连接，用遥控器选择同意。
2. 终端会打印 `TV overlay connected`。电视的配对密钥（client key）保存在 `.map-cache/webos-tv-client.json`，之后运行会自动复用，不会再弹出提示。

注意：

- 密钥文件按电视 IP 地址分别保存，只有你的系统用户能读取（权限 `600`）。拿到它的程序都能控制你的电视，请不要分享；`.map-cache/` 已被 Git 排除。
- 电视的 IP 地址变了，就需要重新配对。建议在路由器里给电视分配固定地址。
- 拒绝授权或提示超时，电视引导会报错退出；重新启动并同意即可。
- 想从头重新配对（比如电视恢复出厂设置后），删除 `.map-cache/webos-tv-client.json` 再启动电视引导。

设置页面还可以调整叠层图标和提示条的位置与大小、界面语言、高速模式（更高的识别频率）以及识别灵敏度。设置保存在 `.map-cache/overlay-settings.json`。

如果认不出位置，请在游戏里把地图适当缩小，让光标周围有更多道路或海岸线。

## 端口

| 端口 | 绑定地址 | 用途 |
| --- | --- | --- |
| 8766 | `127.0.0.1` | 电视引导设置页面 |
| 8767 | 局域网地址 | 叠层数据（仅电视和本机可访问） |
| 19400 | 局域网地址 | PicCap 画面 |

## 发布

浏览器扩展和电视应用共用一个版本号，格式为 `X.Y.Z`（只能是数字，Chrome 和 webOS 都不接受 `-beta` 这类后缀）。扩展、叠层和 `tv_guide.py` 之间的本地接口出现不兼容的改动时升 minor（1.0 之后升 major），修复问题时升 patch。

发布步骤：

```bash
python scripts/bump_version.py 0.2.0
git commit -am "chore(release): v0.2.0"
git push origin main
```

`bump_version.py` 会同时修改 `desktop/browser-extension/manifest.json` 和 `desktop/webos-overlay/appinfo.json` 里的版本号。之后 [Release](.github/workflows/release.yml) 工作流会在 main 上的版本号变化时（包括合并 PR）自动创建或复用对应标签，检查两者都和标签一致，把叠层 `.ipk` 和扩展 `.zip` 上传到 GitHub Release，并在 GitHub Pages 上发布 Homebrew Channel 源。仓库设置里的 **Pages → Source** 需要设为 **GitHub Actions**。仍支持推送标签，无需手动创建 Release。若需恢复已有标签，请在 Actions 页面手动运行 Release 并输入标签；不会覆盖已有安装包，也不会让旧版本覆盖最新源。

想在本地打包叠层，请安装 [webOS CLI](https://webostv.developer.lge.com/develop/tools/cli-installation)，然后运行 `python desktop/package_overlay.py`，安装包和源文件会生成在 `dist/webos`。

## 目录结构

```
desktop/
  matcher.py           地图索引和画面定位
  receiver.py          手机端照片上传后端（本文不涉及）
  tv_guide.py          LG 电视引导
  piccap.py            PicCap / Hyperion FlatBuffer 接收
  map_ui.py            识别游戏内 2D 地图界面
  package_overlay.py   打包 webOS 叠层和 Homebrew 仓库
  browser-extension/   Chrome / Edge 扩展
  webos-overlay/       webOS 叠层应用
.github/workflows/     发布工作流
scripts/               版本号脚本
docs/images/           README 截图
.map-cache/            下载的瓦片、索引和本地设置（不提交）
```

## 鸣谢

- **地图瓦片**：[gtadb.org](https://gtadb.org) and all contributors，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)。Leonida Link 用 [gtadb.org 仓库](https://github.com/rolux/gtadb.org)中的游戏内地图瓦片（`maps/tiles/6/day`）建立参考索引。
- **互动地图**：[GTA 6 Interactive Map by GTABase](https://www.gtabase.com/gta-6/map/)。每次定位的结果都在 GTABase 地图上打开，浏览器扩展和电视引导也在 GTABase 上选取目标。

## 许可证

源代码以 [MIT 许可证](LICENSE) 发布。

许可证只覆盖本仓库中的代码，以下内容不在其范围内：

- gtadb.org 的地图瓦片：运行时拉取到本地 `.map-cache/` 目录，不随本仓库分发，仍按 CC BY 4.0 授权，署名 gtadb.org and all contributors。
- GTABase 网站及其数据。
- `desktop/map-ui-sidebar.png`：截自 GTA VI 地图界面的一小块，用作界面识别模板，版权归 Rockstar Games 所有。
- Grand Theft Auto 及相关名称：Take-Two Interactive 的商标。
