# 资源监控器

* 作者: Alex Hall, Joseph Lee, Kefas Lungu, Beqa Gozalishvili, Tuukka Ojala, Ethin Probst 和其他NVDA贡献者

该插件可读出 CPU 负载，内存使用情况和其他资源使用信息。

## 快捷键

所有命令都支持手动朗读模式。

* NVDA+Shift+E：进入资源监控器命令层。有两种模式：
	* 锁定（较高提示音）：按一次进入命令层后，将保持命令层激活，直到按下 Esc 或未在命令层中定义的按键（见下文）为止。未在命令层中定义的按键将被传递给应用程序。
	* 朗读（较低提示音）：执行资源使用信息命令将读出信息并退出命令层。重复按进入命令层的按键可锁定命令层。

以下层命令可用于获取各个资源的单独使用情况信息：

* 空格：整体资源使用情况信息，包括物理内存的使用率和CPU 平均负载。
* C：CPU（平均处理器负载，如果是多核 CPU，还包括每个核心的负载）
* D：磁盘（固定（内置）、可移动和网络驱动器的已用空间及总空间）
* G（安全模式下不可用）：图形处理器（GPU）的使用情况和温度（如有）
* Shift+G（在安全模式下不可用）：GPU 显存使用情况
* M：内存（物理内存和虚拟内存的使用情况）
* N：网络流量（每个活动网络接口的接收和发送速率）
* O：操作系统信息（Windows 版本、CPU 体系结构以及精确的内部版本号（build.revision））
* U：系统运行时间
* W：无线网络信息（网络名称（SSID）、信号强度、安全类型，如果没有可用网络则提示无 SSID）

您还可分配快捷键来读出单个资源信息，而无需先进入命令层（前往 NVDA 菜单、选项、按键与手势分配自定义命令）。

## 使用说明

此插件不替换 Windows 的任务管理器和其他系统信息程序。另请注意以下事项：

* 连续按两次资源命令或按 Ctrl+NVDA+X 将资源使用信息复制到剪贴板（按 Ctrl+NVDA+X 会复制最后朗读的资源信息）。
* 在安全界面运行插件时，无法将资源信息复制到剪贴板。
* 给出的 CPU 使用情况是针对逻辑处理器而非物理核心。这对于使用超线程的处理器来说是显而易见的，其中 CPU 数量通常是 CPU 核心数量的两倍。在一些较新的计算机上，并非所有 CPU 核心都启用了超线程。
* 如果存在大量磁盘活动，例如复制大文件或查找网络驱动器，则在获取磁盘使用情况信息时可能会出现延迟。
* 网络流量会以字节每秒为单位读出，并包含本地网络流量。该命令大约需要半秒钟。按下其他按键将取消该命令。
* VPN 和虚拟接口可能会读出也通过其他接口传输的流量。
* NVDA会在连接或断开无线网络时发出声音并显示消息。有关如何更改此行为，请参阅下一节。
* In Windows 11, a location access permission dialog can be shown when invoking the wi-fi command for the first time on newer NVDA installations. Select "allow" to continue.
* NVDA 可读出所有已连接 GPU 的 GPU 信息，例如多 GPU 配置。英伟达 GPU 还可提供 GPU 温度。
* 读出 Windows 版本时给出的处理器架构信息中的“AMD64”是指 64 位（x64）的 Intel 和 AMD 处理器。此信息并非指当前使用的实际处理器名称。
* 不支持在 Windows 10/11 LTSC 上安装本插件。

## 设置

您可在 NVDA 设置对话框的“资源监控器”类别配置下列设置：

* 按下时锁定资源监控器命令层：可选择“一次”（默认，锁定命令层）或“重复”（按一次为朗读模式，重复按下则锁定命令层）。
* GPU 温度单位：选择作为 GPU 信息一部分朗读的温度单位（摄氏度或华氏度）。
* 连接或断开无线网络时通知：选择当无线网络连接/断开时，NVDA 如何给出提示（关闭、消息、声音、消息和声音）。
* Data unit notation: select how units are reported for memory, disk usage, and network traffic (default: alternative, KB/MB/...).

有关每个插件版本之间的所做更改，请参阅[插件更新日志（英语）][1]文档。

[1]: https://github.com/kefaslungu/resourceMonitor/blob/main/changes.md
