# 平台、内存与 OS 服务：决策记录

这一页（<https://unixnu.com/zh/porting/platform>）里不需要写代码、但必须留下结论的部分。
逐条的原始观测在 [`porting.toml`](../porting.toml)，这里只写“为什么这么定”。
待三个 area 的措辞稳定后，把它们并入 `porting.toml` 的 `[[area]]` 序列；本文件是它们的草稿，不是替代品。

---

## 1. 内存：四个数各是什么

| 数值 | 出处 | 含义 |
|---|---|---|
| 6 GiB | 硬件 | LPDDR4 物理容量 |
| `0x1_0000_0000 + 0x7e2c0000`（1.97 GiB） | `dts/rmx1901.dts` 的 `memory@100000000` | 高半区的硬件地址窗口 |
| `0x20000000`（512 MiB） | `board.toml` → `payload.owned_memory_size` | 真正交给 XNU 的连续窗口 |
| `DRAM: 2 GiB` | U-Boot 启动打印 | U-Boot 自己看到并重定位用的范围 |

结论：**四者不是同一个口径，任何两个直接比较都是错的**。文档要求的“两者都应与实际 UEFI 内存映射一致”只能对齐到 U-Boot 的 EFI 内存图（低半区 `0x8000_0000 + 0x7e2c_0000`），因为高半区根本不在那张图里。

实测边界：给 `0x7e000000`（1.97 GiB）时 DarwinBoot 返回 `out of resources`（`EFI_OUT_OF_RESOURCES`），内核从未被进入；给 `0x20000000` 时正常启动并打印 `MEM totalMiB=512`。

未证实、不臆断的一点：`dts/rmx1901.dts` 里那个 `memory@100000000` 节点到底被哪个已加载组件读取过。`ArmDTPlatform` 不使用它（它只发 NVRAM 代理、CPU nub 和 arm-io 设备 nub），实际生效的是 `owned_memory_size`。**在追踪到具体读取方之前，不改这个节点**——改一个没人读的节点只能制造“修好了”的假象，改一个有人读的节点则可能直接启动失败。

---

## 2. DMA：不实现 `ArmSmmu4K`，且这是决策而不是遗漏

文档把 `ArmSmmu4K` 列为“页表分配、映射和上下文编程，先匹配目标 SMMU 版本”。我们的判断是**不实现**，依据：

1. **不是同一代硬件。** `ArmSmmu4K` 描述的是 Apple 那套 4K 页表 + 自有上下文格式的 SMMU。SDM710 的 APPS SMMU 是 QCOM 的 SMMU-500（`arm,mmu-500`），寄存器布局和上下文描述符都不同，照抄只会得到一张错的表。
2. **设备树里没有 `iommus`。** ColorOS C.14 的 DTB 中 `ufshc@1d84000` 不带 `iommus`，只有一个主机控制器和 PHY。我们没有把一个不存在的归属关系编出来。
3. **固件没有建表。** 本机固件是 U-Boot，它不给 APPS SMMU 编程，SMMU 保持直通。序列里的 `non-apple-iommu-bootstrap.patch` 和 `zzx-pmap-sync-64bit-pa.patch` 就是按这个前提写的。
4. **身份映射已被实测支撑。** UFS 六个 LUN 枚举、LUN0 的 GPT 解析、384 次块请求全部成功——这些请求都是控制器直发物理地址完成的。文档要求的“各外设在提交任务前能访问其 DMA 范围”在 PA = IOVA 下成立。

代价要说清：没有 SMMU 就没有故障隔离，任何驱动拿到错指针都是写穿整机内存，而不是一个可诊断的 DMA 错误。目前接受这个代价，因为目标是把系统跑起来，而不是做安全模型。

---

## 3. E/P 簇：顺序是硬的，不能拆

UniXNU 自己的设备记录写得很硬：`unixnu,cluster-type` **must never ship without** `native-smp-type-clusters.patch`。`MAX_CPU_CLUSTERS` 还是 1 时，拓扑解析器取 `phys_cluster_id = (cluster_type == P)` 得到 1，写 `cluster_phys_to_logical[1]`，越界；release 构建不 assert，内核在控制台起来前就死。

所以顺序固定为：

1. 拓扑补丁（等价于 `native-smp-type-clusters.patch`）+ `MAX_CPU_CLUSTERS = 2`
2. `dts/rmx1901.dts` 给 8 个 cpu 节点加 `unixnu,cluster-type`（`cpu@0…@500` 为 `E`，`cpu@600/@700` 为 `P`）
3. Edge 策略补丁（amp）：UI 与固定优先级线程留在 P 簇

其中第 2 步的格式已验证可行：ADT 生成器 `scripts/unixnu/devicetree.py` 读 `unixnu,cluster-type`，按 `'E'`/`'P'` 写成一个 u32 字符属性。

2026-12-12 的记录：只做了第 2 步的尝试（`de66b8d`），因为第 1 步不在，已由 `ec6af31` 完整回滚。`scripts/preflight.py` 的规则 A 现在会直接拦住这个组合。

---

## 4. OS 服务：两项缺席与一项替代

| 文档要求 | 本仓状态 | 处理 |
|---|---|---|
| `AppleKeyStoreState`：按 OS 确认 selector 与状态回调，接入初始化与事件调用方 | 不在 `[components] include` 里，全仓无入口 | **待办**：接口需要读组件仓库再定；在读到之前不接，也不写“已适配” |
| `ShengPreflight`：阅读其板级检查，再为目标固件和内存布局写检查 | 官方组件校验 UEFI 固件卷，本机是 U-Boot，无卷可校 | **已用替代兑现**：`scripts/preflight.py` + `preflight.yml`，规则是 dts / `board.toml` / 补丁序列三者自洽 |
| `VerifiedRoot`：目标镜像通过策略验证 | 空锚点，fail-closed 在 `VR_KEY`，靠 `rmx1901-allow-unverified=1` 放行 | **已知偏差**，不算通过 |
