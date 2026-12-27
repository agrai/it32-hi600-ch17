# iT32 × Hi600 · CH17

用一台普通版神牛 iT32 在同一次曝光中引闪神牛 AD200Pro II 和金贝 Hi600，分别控制手动功率和组别开关。无需 ESP32 或外置无线转发器。

**非官方实验项目。** 仅提供补丁源码和离线模拟测试。刷写可能导致设备无法启动，恢复能力未经验证。请保留原固件，并确认当地无线电使用要求。不要将普通版 iT32 固件用于 iT32R。

**新增实验**　[X5O / X5N 分离调功与 Q4O 三灯中继](EXPERIMENTS.md)。Q4O 在 CH17 的调功仍未解决，中继在 1/200 秒有半幅受光反馈。下文记录默认混闪版。

## 普通版 iT32 Multi R42 实验版

仅适用于普通版 iT32 V1.18，不可用于 iT32R。此版本将 CH17 混闪与分组、X5O 和 X5N 分离调功、RX CH32 中继 Test4 移植到 R42。具体频道和限制见[实验说明](EXPERIMENTS.md)。Hi600 和 Q4O 沿用原有配套版本。

1. 按下文「从源码构建」准备旧版 iT32 和 Hi600 两个输入。脚本会在内存中重建 Test4 作为对照，不需要 R37。
2. 另从[上游 R42 发布页](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r42-20261227)取得普通版 iT32_V1.18.bin，另存为 `inputs/iT32_R42.bin`。保留原输入，遵守上游使用条款。
3. 在仓库根目录运行以下命令。脚本仅生成本地文件，不连接设备。

```shell
python -m pip install -r requirements.txt
python build_r42.py
```

| 文件 | SHA-256 |
| --- | --- |
| inputs/iT32_R42.bin | 7f6672a1cfa42cf86b8162e8e80158dd43e6243e2f35bcfc111a5ed4e427ee4b |
| dist/r42/iT32_V1.18.bin | 08f65b3db57d2999ed2ebe3fb8e1347c2bb7703a5c63bd483869a24f36642c44 |

脚本在 R42 的底座镜像上重新应用补丁，将 X5N 的扩展代码移出上游新增代码区。离线模拟通过了 50 轮中继、808 次功率发送、分组开关和两款底座的升级传输。**尚未实机验证**，不保证快门同步或升级成功。底座装回后可能自动更新，更新期间勿断电或分离。原有 `build.py` 和 `build_relay.py` 仍生成各自的旧版。

## 默认混闪版实拍记录

松下 S5M2X，机械快门单张 1/60 秒。普通版 iT32 运行 V5，Hi600 运行 V4。AD200Pro II 和 Q4O 无需改动。TEST 双灯引闪、同一张照片双灯受光、独立调节功率和单独关闭分组均通过。

| 设备 | 设置 |
| --- | --- |
| iT32 | 发射模式，CH17，A、B 均选 M，先设 1/32，关闭 C、D |
| AD200Pro II | 无线接收，CH17，A 组，ID 与 iT32 一致 |
| Hi600 | 分离 Q4O，无线从属，CH17，B 组，应显示 5.0 |

关闭光引闪。让两灯分别照向墙面左右，等回电后依次拍双灯、仅 A、仅 B。把 B 调到 1/16，Hi600 应显示 6.0，A 应保持不变。

金贝支持 A–D 手动组。两种指令先后发送，尚未测量放电间隔、最高同步速度或连拍可靠性。金贝 TTL 和高速同步不在支持范围内。需要原 Q4O 控制时可切换到其他频道。

## 从源码构建

请自行取得下列文件并放入项目根目录的 inputs 文件夹。iT32 输入来自 [godox-low-power-firmware](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-sony-zh-20261214) 的普通版修改固件。Hi600 输入为金贝 V1.0.1 的指定构建。同版本号可能存在不同文件，以 SHA-256 为准。

| 输入文件 | SHA-256 |
| --- | --- |
| iT32_V1.18.bin | 3a1f360d00064bb645ec6fee0e6b09741e436c1cc6f065c816b680e39d41673a |
| Hi600_V1.0.1_202611161450.bin | 4c8cad2a388b1bc2b4ab868717656af77ccffa2dc0f53bfa62c93a240b397820 |

Windows PowerShell 下安装 Python 3 后，在仓库根目录运行

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
~~~

脚本校验输入、在内存生成补丁并模拟执行，通过后写入 dist 文件夹。不会连接设备或自动刷机。输入与输出同名，注意区分。校验失败时请核对文件来源，不要跳过检查。已有不同输出时请先备份并移走旧文件。

| 输出 | SHA-256 |
| --- | --- |
| iT32 V5 | 75437b1d168ac92ac632a27d821278082447eb21000f483139fac4157b72012b |
| Hi600 V4 | bb18eddd7c309ef64c65c9525f9ec6bacb5c7969ef6c7de17c69df4bd195adfb |

## 实现与验证

- dual_rf.py、build_tx250.py 和 channel.py 实现无线参数切换、发送及频道判断。
- build_power.py 和 build_groups.py 构造功率包及组别掩码。金贝短包载荷为 0xE0 加四组开关位，最低位对应 A。
- build.py 在 CH17 先调用原有神牛 D5 发送函数，再发金贝分组帧并恢复无线配置。其他频道沿用神牛发送路径。
- Unicorn 模拟覆盖 368 项调用路径、324 项分组配置、254 条其他命令、808 次功率发送。compare_hi600.py 和 power_check.py 检查金贝接收分发。模拟无法验证真实射频和曝光。

反馈问题时请注明机型、固件哈希、频道、组别和快门速度。请勿附带固件、序列号或账号信息。

## 许可

本项目原创补丁及测试代码采用 [GPL-3.0-only](LICENSE)。仓库不包含第三方固件，本许可不覆盖原厂或第三方固件。感谢上游项目提供 iT32 修改固件和研究资料。
