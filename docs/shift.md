# 绢续 · 刺绣底绢补染裁配值班交接

上游提供刺绣底绢标样、染缸批和布段，下游采用可追扣库存和复核色差的补染裁配单。

实测照明条件异议、染缸留样撤销或布段余量变更会阻断裁配重放。在线计算依据为CIELAB 欧氏距离、宽幅适配、整片裁余与本作坊余量。

## 模块和业务规则

- 底绢标样。固色册包含 CIELAB 坐标与允许色差；撤标前检查染缸是否仍有有效留样。
- 染缸留样。留样色差和光源分开检查，色差增大或光源争议时保留可追溯的停用记录。
- 整幅与布段。每卷固定染缸与经纬，裁配会扣布并同步修订号，破损登记不能取走已有裁配。
- 纸样候选。候选必须匹配经纬、房间、成品净宽和连续裁长，按色差、裁余、卷码排序。
- 裁配和撤销。原料扣减、纸样状态和裁配记载同一事务提交；后续色差预警不会默默恢复已剪库存。

## 使用演示记录走完整班次

1. `pick-bolts`（operator）提交 `{"pattern": "Jacket42"}`。响应状态 200，核对 `{"cut": 4, "reason": "matched"}`。
2. `cut-panels`（admin）提交 `{"reservation": "RES-1", "pattern": "Jacket42", "bolt": "LOT-A", "pattern_revision": 1, "bolt_revision": 1, "vat_revision": 1}`。响应状态 200，核对 `{"metres": 4, "vat_revision": 1}`。
3. `bolt-record`（viewer）提交 `{"bolt": "LOT-A"}`。响应状态 200，核对 `{"metres": 8, "rev": 2}`。
4. `repeat-colour-check`（operator）提交 `{"vat": "K052", "label": "edge", "lightness": 61, "a_coord": 8, "b_coord": -6, "method": "d65"}`。响应状态 200，核对 `{"method": "d65"}`。
5. `cut-panels`（admin）提交 `{"reservation": "RES-2", "pattern": "Jacket42", "bolt": "LOT-A", "pattern_revision": 1, "bolt_revision": 1, "vat_revision": 1}`。响应状态 409，核对 `{"error": "lost_match"}`。
