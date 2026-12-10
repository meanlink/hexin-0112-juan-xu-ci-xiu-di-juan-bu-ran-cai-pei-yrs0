# 绢续 · 刺绣底绢补染裁配值班交接

上游提供刺绣底绢标样、染缸批和布段，下游采用可追扣库存和复核色差的补染裁配单。

实测照明条件异议、染缸留样撤销或布段余量变更会阻断裁配重放。在线计算依据为CIELAB 欧氏距离、宽幅适配、整片裁余与本作坊余量。

## 模块和业务规则

- 底绢标样。固色册包含 CIELAB 坐标与允许色差；撤标前检查染缸是否仍有有效留样。
- 染缸留样。留样色差和光源分开检查，色差增大或光源争议时保留可追溯的停用记录。复测色差按十进制精确裁决：D65 下原留样（49,8,8）对复测（49,9.8,10.4）的距离恰为三点，必须保持可用；只有严格大于三点（含任何十进制“略超”）才隔离，避免二进制浮点把 3.0000000000000004 当成越界。同缸同标签的同一张复测重复提交只登记一次、不重复升版。
- 整幅与布段。每卷固定染缸与经纬，裁配会扣布并同步修订号，破损登记不能取走已有裁配。长度判定按十进制精确值裁决（毫米边界），样长与布段同缩到十分之一时候选集合不变，短一毫米的布段不得入选；大库存查询走 `bolts_candidate_slice` 等索引保持毫秒级。
- 纸样候选。候选必须匹配经纬、房间、成品净宽和连续裁长，按色差、裁余、卷码排序。`decide-bolt`（或 `pick-bolts` 带 `allocate`）额外识别同作坊开放纸样之间“唯一够长且颜色合格”的关键布段：六米大件保留唯一长段，三片一米单改派恰好用尽的三米短段。
- 拆验派工。隔离缸的绣片先扣住，每缸当班只拆验一件：`dispatch-inspection` 在该缸全部原裁单中按米数降序、裁单号升序选定用绢最多的那件（甲坊六米大件）；同坊同款同尺的三件一米小件构成参照组，派中其中一件时同组其余裁单挂 `reference_reservation` 但仍为 `pending`。派工以缸号为主键持久化（`inspection_dispatches`），两坊并发提交或回执丢失重试都经 get-or-create 取回同一张获派原裁单，其余裁单逐缸可核对为待复核；`inspection-by-vat` 按缸号返回派工与全部裁单状态。
- 裁配和撤销。原料扣减、纸样状态和裁配记载同一事务提交；后续色差预警不会默默恢复已剪库存。同一 `reservation` 的并发签署与丢回执重试只扣一份料并回放原裁单的布号和实裁长度，`cut-panels` 同时支持 `Idempotency-Key` 回执缓存；派工命令同样支持幂等键，且缸号自然键是跨作坊并发的最终保证。

## 使用演示记录走完整班次

1. `pick-bolts`（operator）提交 `{"pattern": "Jacket42"}`。响应状态 200，核对 `{"cut": 4, "reason": "matched"}`。
2. `cut-panels`（admin）提交 `{"reservation": "RES-1", "pattern": "Jacket42", "bolt": "LOT-A", "pattern_revision": 1, "bolt_revision": 1, "vat_revision": 1}`。响应状态 200，核对 `{"metres": 4, "vat_revision": 1}`。
3. `bolt-record`（viewer）提交 `{"bolt": "LOT-A"}`。响应状态 200，核对 `{"metres": 8, "rev": 2}`。
4. `repeat-colour-check`（operator）提交 `{"vat": "K052", "label": "edge", "lightness": 61, "a_coord": 8, "b_coord": -6, "method": "d65"}`。响应状态 200，核对 `{"method": "d65"}`。
5. `cut-panels`（admin）提交 `{"reservation": "RES-2", "pattern": "Jacket42", "bolt": "LOT-A", "pattern_revision": 1, "bolt_revision": 1, "vat_revision": 1}`。响应状态 409，核对 `{"error": "lost_match"}`。
