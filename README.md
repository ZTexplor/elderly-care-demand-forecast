# elderly-care-demand-forecast

电工数学建模竞赛 B 题「嵌入式社区养老服务站的建设与优化」问题 1 的求解：用离散时间马尔可夫递推预测未来五年各小区老人结构，并测算第 5 年末的月服务需求。

> 状态：**仅完成问题 1（1.1–1.3）**。问题 2（选址）与问题 3 未实现，本仓库不包含对应代码或论文。

## 模型内容

- **1.1 人口结构递推**：状态为自理 $S$、半失能 $H$、失能 $D$ 三类老人，考虑年死亡率 $d=0.05$、新增老人比例 $r=0.07$ 及附件给出的转移概率 $p_{SH}$、$p_{HD}$：
  $$S_{t+1}=S_t(1-d-p_{SH})+rN_t,\quad H_{t+1}=H_t(1-d-p_{HD})+p_{SH}S_t,\quad D_{t+1}=D_t(1-d)+p_{HD}H_t$$
- **1.2 理论月需求**：按每类老人数 × 各服务月均需求频次，汇总第 5 年末 10 个小区 6 项服务的需求次数。
- **1.3 消费约束**：当某小区某类老人的理论月消费超过「月收入 × 消费上限比例」时，各服务次数按等比例缩减并向下取整；最后跨老人类型汇总。

详细推导、假设、符号与手算校验见 `docs/problem1-modeling-notes.md`。

## 环境与依赖

- 验证环境：Windows 11，Python 3.14.2
- 依赖（见 `requirements.txt`）：pandas 3.0.3、numpy 2.4.4、openpyxl 3.1.5
- 安装：`pip install -r requirements.txt`

## 运行方式

1. 将竞赛主办方提供的 5 个原始附件放入 `data/`（文件名见 `data/README.md`，仓库不分发附件原件）。
2. 在仓库根目录执行：

```powershell
# 打印问题 1 全部求解过程与结果（1.1 / 1.2 / 1.3）
python src/problem1.py

# 结构化验证：数据完整性、递推、A 小区手算交叉校验、总量一致性等 37 项检查
python src/verify.py

# 重新生成 results/ 下的 10 个 CSV
python src/export-results.py
```

归档时验证：三个脚本均以 exit 0 结束，`verify.py` 输出 `PASS（37 ✓ / 0 ✗）`；`export-results.py` 重算得到的 10 个 CSV 与原始结果文件字节级一致。

## 目录结构

```text
elderly-care-demand-forecast/
├─ README.md
├─ requirements.txt
├─ .gitignore
├─ src/
│  ├─ data.py               读取 5 个赛题附件，返回标准列名的 DataFrame
│  ├─ problem1.py           问题 1 模型：forecast_elderly / theoretical_demand / constrained_demand
│  ├─ verify.py             37 项一致性校验
│  └─ export-results.py     重新计算并导出 results/*.csv
├─ docs/
│  └─ problem1-modeling-notes.md   问题 1 建模说明（假设、符号、公式、推导与手算）
├─ results/
│  ├─ forecast-year1.csv … forecast-year5.csv   1.1 各年末三类老人与 60+ 总人口
│  ├─ theoretical-demand.csv                    1.2 第 5 年末理论月需求（服务 × 小区）
│  ├─ constrained-self-care.csv / -semi-disabled.csv / -disabled.csv
│  └─ constrained-total.csv                     1.3 消费约束后实际月需求与汇总
└─ data/
   └─ README.md             附件放置说明（附件原件不入库）
```

## 说明

- 原工程中的 `.claude/`、`.idea/`、`__pycache__/`、`.rar` 打包副本和 IDE 配置均已剔除。
- `src/data.py` 的根路径已从本机绝对路径改为相对仓库根目录的 `data/`；原模块名与输出文件名统一为英文小写。`data.py` 中的 `load_cost`、`load_distance`、`load_satisfaction` 是为后续问题预留的读取函数，问题 1 未调用。
- 赛题原件及附件数据不在本仓库，引用时请以主办方发布版本为准。
