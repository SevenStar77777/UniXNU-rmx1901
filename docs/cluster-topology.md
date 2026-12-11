# Cluster topology: step 1 of /zh/porting/platform

Three separate pieces. None of them is in the tree as a working whole, and that is
the only reason the page's first step still reads incomplete.

| piece | state | where |
|---|---|---|
| `MAX_CPU_CLUSTERS` 2 and `__ARM_AMP__` | written, verified, **not in series** | `patches/xnu/zzzzzzzzzzzzzzzzzzzzzzzzzzzzz-rmx1901-amp-clusters.patch` |
| eight `unixnu,cluster-type` properties | not written | `dts/rmx1901.dts` |
| Edge scheduling policy | not enabled | `armcpu-edge=1` boot-arg and `CONFIG_SCHED_EDGE` |

## 1 and 2 have to land together

`osfmk/arm64/machine_routines.c:1090` derives a physical cluster index as
`(cpu->cluster_type == CLUSTER_TYPE_P)`, so a P core is 1. `cluster_phys_to_logical[]`
is sized `[MAX_CPU_CLUSTER_PHY_ID + 1]` at `:1006` from `MAX_CPU_CLUSTERS - 1`, and
under `MAX_CPU_CLUSTERS 1` that array holds one element. The guard at `:1099` is an
assert, which release builds compile out. So the properties alone are an
out-of-bounds stack write that kills the kernel before the console appears.

In the other direction the patch alone is inert: with no `cluster-type` property
every CPU parses as `CLUSTER_TYPE_SMP`, `SMP != P`, the index stays 0 and
`num_clusters` stays 1. Confirmed by preprocessing the header: `MAX_CPU_CLUSTERS`
becomes 2, `MAX_CPU_CLUSTER_PHY_ID` becomes 1, `__ARM_AMP__` survives the
`#undef` at `board_config.h:168`.

`scripts/preflight.py` rule A refuses either half on its own.

## The ArmCpu question, settled by source

The platform page links `UniXNU/ArmCpu@9066b53`, where both registration paths set
`info.cluster_type = ml_get_boot_cluster_type()` (`:402`, `:452`) and
`ml_cpu_init_completed()` is never called -- so no cluster split could reach the
psets. That is not the revision this board builds. The component catalog pins
`UniXNU/ArmCpu@5f370269`, which matches per CPU:

- `:225` `clusterType(physical)` looks up `topology->cpus[i].cluster_type` by
  `phys_id`, falling back to the boot cluster only if the CPU is unknown;
- `:612` and `:667` store that into `info.cluster_type`;
- `:727` calls `ml_cpu_init_completed()` once every core has started, gated on the
  `armcpu-edge` boot-arg (default 0).

So the ADT tags do reach the processor record today. What is missing is only the
final opt-in.

## Activation, in one commit

1. append the amp patch to `patches/xnu/series`;
2. add `unixnu,cluster-type = "E"` to `cpu@0` .. `cpu@500` and `"P"` to `cpu@600`,
   `cpu@700` in `dts/rmx1901.dts` (six A55, two A75, flat Kryo 360 affinity);
3. `python3 scripts/preflight.py .` must stay green;
4. for Edge policy on top, add `CONFIG_SCHED_EDGE=y` and boot-arg `armcpu-edge=1`.

Observable on the console, from `machine_routines.c:1500`:
`pset_create(cluster_id=1)` with `PSET_AMP_P`, and the E cores in a second pset.
Without `__ARM_AMP__` every cluster becomes `PSET_SMP`, which is two address
ranges and not two clusters.

## Why it is not on yet

The tree is mid-bisect on the decmpfs round (`12aa` .. `13an` in the series).
Turning on a second cluster changes pset layout and the AMP accounting in
`bsd/kern/sys_recount.c`, `kern_memorystatus.c`, `kern_sysctl.c` and
`sys_generic.c`, which would move the ground under that bisect for no gain in it.
Both halves are ready; they go in together, bought by one flash.
