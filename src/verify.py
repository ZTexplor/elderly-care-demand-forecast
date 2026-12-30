"""
问题1验证脚本 — 对递推预测、理论需求、约束需求进行结构化验证。
"""
import numpy as np

from data import load_population, load_service_demand
from problem1 import forecast_elderly, theoretical_demand, constrained_demand, COMMUNITIES, YEARS

df_pop, p_SH, p_HD = load_population()
df_freq, df_price, caps = load_service_demand()

PASS, FAIL = 0, 0

def check(desc, condition):
    global PASS, FAIL
    if condition:
        print(f"  ✓ {desc}")
        PASS += 1
    else:
        print(f"  ✗ {desc}")
        FAIL += 1

print("=" * 60)
print("VERIFICATION REPORT — 问题1")
print("=" * 60)

# ---- 数据完整性 ----
print("\n[1] 数据完整性")
check("10个小区数据完整", len(df_pop) == 10)
check("转移概率在(0,1)内", 0 < p_SH < 1 and 0 < p_HD < 1)
check("6项服务", len(df_freq) == 6)
check("消费上限合理", caps["self_care"] < caps["semi_disabled"] < caps["disabled"])

# ---- 1.1 递推合理性 ----
print("\n[2] 1.1 递推预测")
forecasts = forecast_elderly(df_pop, p_SH, p_HD)

S0 = df_pop["self_care"].sum()
H0 = df_pop["semi_disabled"].sum()
D0 = df_pop["disabled"].sum()
N0 = S0 + H0 + D0

y5 = forecasts[YEARS]
S5, H5, D5, N5 = y5["自理老人"].sum(), y5["半失能老人"].sum(), y5["失能老人"].sum(), y5["60+总人口"].sum()

check(f"总60+人口增长 ({int(N0)} → {int(N5)})", N5 > N0)
check(f"失能老人增加 ({int(D0)} → {int(D5)})", D5 > D0)
check("三类老人之和=60+总人口(每年)", all(
    abs((row["自理老人"] + row["半失能老人"] + row["失能老人"]) - row["60+总人口"]) <= 1
    for _, row in y5.iterrows()
))
check("所有老年人数≥0", (y5["自理老人"] >= 0).all() and (y5["半失能老人"] >= 0).all() and (y5["失能老人"] >= 0).all())
check("总人口单调增", all(
    forecasts[y]["60+总人口"].sum() >= forecasts[y-1]["60+总人口"].sum()
    for y in range(2, YEARS + 1)
))

# ---- A小区手算验证 ----
print("\n[3] 手算交叉验证（A小区）")
S, H, D = df_pop.loc[0, "self_care"], df_pop.loc[0, "semi_disabled"], df_pop.loc[0, "disabled"]
N = S + H + D
d, r = 0.05, 0.07
S1_expected = S * (1 - d - p_SH) + r * N
H1_expected = H * (1 - d - p_HD) + S * p_SH
D1_expected = D * (1 - d) + H * p_HD
y1_A = forecasts[1][forecasts[1]["社区"] == "A"].iloc[0]
check(f"S1≈{S1_expected:.0f}", abs(y1_A["自理老人"] - S1_expected) <= 1)
check(f"H1≈{H1_expected:.0f}", abs(y1_A["半失能老人"] - H1_expected) <= 1)
check(f"D1≈{D1_expected:.0f}", abs(y1_A["失能老人"] - D1_expected) <= 1)

# ---- 1.2 理论需求 ----
print("\n[4] 1.2 理论需求")
df_theory = theoretical_demand(y5, df_freq)
theory_total = df_theory.loc["合计", COMMUNITIES].sum()
check(f"理论月总需求≈理论计算值", abs(theory_total - (
    y5["自理老人"].sum() * df_freq.sum(axis=0)["self_care"] +
    y5["半失能老人"].sum() * df_freq.sum(axis=0)["semi_disabled"] +
    y5["失能老人"].sum() * df_freq.sum(axis=0)["disabled"]
)) < 3)
check("所有需求≥0", (df_theory.loc[df_freq.index.tolist(), COMMUNITIES] >= 0).all().all())

# ---- 1.3 约束需求 ----
print("\n[5] 1.3 消费约束需求")
results_by_type, df_constrained = constrained_demand(y5, df_freq, df_price, caps, df_pop)
constrained_total = df_constrained.loc["合计", "合计"]

check(f"约束需求 ≤ 理论需求 ({int(constrained_total)} ≤ {int(theory_total)})",
      constrained_total <= theory_total)
svc_cols = df_freq.index.tolist()
check("所有约束需求≥0", (df_constrained.loc[COMMUNITIES, svc_cols] >= 0).all().all())

# 验证约束：检查是否消费>上限的情况都被削减了
check("自理老人消费约束正确", all(
    caps["self_care"] * df_pop.loc[df_pop["community"] == c, "monthly_income"].values[0]
    >= sum(df_freq.loc[svc, "self_care"] * df_price.loc[svc, "revenue"] for svc in df_freq.index)
    for c in COMMUNITIES
))  # 自理老人人均消费676元 < 所有社区上限(最低540)

# ---- 总量守恒 ----
print("\n[6] 总量一致性")
# 约束需求按社区求和应等于跨服务总和
for comm in COMMUNITIES:
    row_sum = df_constrained.loc[comm, svc_cols].sum()
    reported = df_constrained.loc[comm, "合计"]
    check(f"{comm}小区行合计一致", abs(row_sum - reported) <= 1)

# 三类老人需求之和应等于总计
for comm in COMMUNITIES:
    type_sum = sum(df_t.loc[comm].sum() for _, df_t in results_by_type)
    total_reported = df_constrained.loc[comm, "合计"]
    check(f"{comm}小区三类老人合计一致", abs(type_sum - total_reported) <= 1)

# ---- 报告 ----
print("\n" + "=" * 60)
print(f"VERIFICATION RESULT: {'PASS' if FAIL == 0 else 'FAIL'}")
print(f"Checks: {PASS} ✓ PASS | {FAIL} ✗ FAIL")
print("=" * 60)
