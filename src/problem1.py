"""
问题1：未来五年老人数量与服务需求量预测
=============================================
1.1 — Markov递推预测各类老人数量
1.2 — 理论月服务需求（未含消费约束）
1.3 — 消费约束下实际月服务需求
"""
import numpy as np
import pandas as pd

from data import load_population, load_service_demand

# ============================================================
# 全局参数
# ============================================================
ANNUAL_DEATH_RATE = 0.05       # d: 自然死亡率
NEW_ELDERLY_RATE = 0.07        # r: 年新增老人 / 当前60+总量
YEARS = 5                      # 预测年限
COMMUNITIES = list("ABCDEFGHIJ")  # 10个小区

# ============================================================
# 1.1 老人数量递推预测
# ============================================================

def forecast_elderly(df_pop, p_SH, p_HD):
    """
    Markov递推模型：预测第1~5年末各类老人数量。
    状态：S(自理), H(半失能), D(失能)
    递推：
        S_{t+1} = S_t*(1-d-p_SH) + r*N_t
        H_{t+1} = H_t*(1-d-p_HD) + S_t*p_SH
        D_{t+1} = D_t*(1-d) + H_t*p_HD
    返回: dict[year] -> DataFrame(community x [S,H,D,N])
    """
    d, r = ANNUAL_DEATH_RATE, NEW_ELDERLY_RATE
    S0 = df_pop["self_care"].values.astype(float)
    H0 = df_pop["semi_disabled"].values.astype(float)
    D0 = df_pop["disabled"].values.astype(float)
    N0 = S0 + H0 + D0

    results = {}
    S, H, D, N = S0.copy(), H0.copy(), D0.copy(), N0.copy()

    for year in range(1, YEARS + 1):
        S_new = S * (1 - d - p_SH) + r * N
        H_new = H * (1 - d - p_HD) + S * p_SH
        D_new = D * (1 - d) + H * p_HD
        S, H, D = S_new, H_new, D_new
        N = S + H + D
        df = pd.DataFrame({
            "社区": COMMUNITIES,
            "自理老人": np.round(S).astype(int),
            "半失能老人": np.round(H).astype(int),
            "失能老人": np.round(D).astype(int),
            "60+总人口": np.round(N).astype(int),
        })
        results[year] = df
    return results


# ============================================================
# 1.2 理论月服务需求（无消费约束）
# ============================================================

def theoretical_demand(forecast_year5, df_freq):
    """
    第5年末每小区每项服务的理论月需求次数。
    理论需求 = Σ_{老人类型} (该类老人数 × 月均需求频次[服务][类型])
    """
    services = df_freq.index.tolist()
    types = ["self_care", "semi_disabled", "disabled"]
    type_map = {"self_care": "自理老人", "semi_disabled": "半失能老人", "disabled": "失能老人"}

    results = {}
    all_demand = []

    for svc in services:
        demand_per_comm = []
        for i, comm in enumerate(COMMUNITIES):
            total = 0
            for abbr, label in type_map.items():
                count = forecast_year5.loc[
                    forecast_year5["社区"] == comm, label
                ].values[0]
                freq = df_freq.loc[svc, abbr]
                total += count * freq
            demand_per_comm.append(np.round(total).astype(int))
        results[svc] = demand_per_comm
        all_demand.append(demand_per_comm)

    # 构建DataFrame：行=服务，列=小区
    df = pd.DataFrame(
        all_demand,
        index=services,
        columns=COMMUNITIES,
    )
    # 添加合计列
    df["合计"] = df.sum(axis=1)
    # 添加合计行
    df.loc["合计"] = df.sum(axis=0)
    return df


# ============================================================
# 1.3 消费约束下的实际需求
# ============================================================

def constrained_demand(forecast_year5, df_freq, df_price, caps, df_pop):
    """
    消费约束下的第5年末实际需求。
    规则：理论消费金额>月消费上限 → 等比例削减各服务次数（取整）
    """
    services = df_freq.index.tolist()
    type_map = {
        "self_care": ("自理老人", "self_care"),
        "semi_disabled": ("半失能老人", "semi_disabled"),
        "disabled": ("失能老人", "disabled"),
    }

    # 先构建每小区、每类老人的理论需求矩阵
    results_by_type = {}  # type -> (10, 6) array
    for abbr, (label, cap_key) in type_map.items():
        demand = np.zeros((len(COMMUNITIES), len(services)))
        for j, svc in enumerate(services):
            for i, comm in enumerate(COMMUNITIES):
                count = forecast_year5.loc[
                    forecast_year5["社区"] == comm, label
                ].values[0]
                demand[i, j] = count * df_freq.loc[svc, abbr]
        results_by_type[abbr] = demand

    # 消费上限计算
    incomes = forecast_year5["社区"].map(
        lambda c: df_pop.loc[df_pop["community"] == c, "monthly_income"].values[0]
    ).values

    all_constrained = []
    for abbr, (label, cap_key) in type_map.items():
        demand = results_by_type[abbr].copy()  # community-level (10, 6)，理论总次数
        for i, comm in enumerate(COMMUNITIES):
            # 该社区该类老人数
            count = forecast_year5.loc[
                forecast_year5["社区"] == comm, label
            ].values[0]
            if count == 0:
                continue
            # 每人月消费上限（元）
            per_cap = incomes[i] * caps[cap_key]
            # 每人的理论月消费金额
            per_monthly_cost = 0.0
            for j, svc in enumerate(services):
                per_monthly_cost += (demand[i, j] / count) * df_price.loc[svc, "revenue"]
            if per_monthly_cost > per_cap and per_monthly_cost > 0:
                scale = per_cap / per_monthly_cost
                for j in range(len(services)):
                    demand[i, j] = int(np.floor(demand[i, j] * scale))
            else:
                demand[i, :] = np.round(demand[i, :]).astype(int)
        df_type = pd.DataFrame(
            demand, index=COMMUNITIES, columns=services
        )
        df_type.index.name = f"{abbr}_社区"
        all_constrained.append((abbr, df_type))

    # 按服务汇总(跨老人类型)
    total = np.zeros((len(COMMUNITIES), len(services)))
    for abbr, df_t in all_constrained:
        total += df_t.values
    df_total = pd.DataFrame(total, index=COMMUNITIES, columns=services)
    df_total["合计"] = df_total.sum(axis=1)
    df_total.loc["合计"] = df_total.sum(axis=0)

    return all_constrained, df_total


# ============================================================
# 主程序
# ============================================================

if __name__ == "__main__":
    np.set_printoptions(precision=0, suppress=True)

    print("=" * 70)
    print("问题1：五年老人数量与服务需求预测")
    print("=" * 70)

    # 加载数据
    df_pop, p_SH, p_HD = load_population()
    df_pop_global = df_pop  # 供1.3使用
    df_freq, df_price, caps = load_service_demand()

    print(f"\n转移概率: 自理→半失能={p_SH}, 半失能→失能={p_HD}")
    print(f"消费上限: 自理≤{caps['self_care']*100}%, 半失能≤{caps['semi_disabled']*100}%, 失能≤{caps['disabled']*100}%")

    # ---- 1.1 预测 ----
    print("\n" + "-" * 50)
    print("1.1 各年老人数量预测")
    print("-" * 50)

    forecasts = forecast_elderly(df_pop, p_SH, p_HD)

    for year in range(1, YEARS + 1):
        print(f"\n--- 第{year}年末 ---")
        print(forecasts[year].to_string(index=False))

    # ---- 1.2 理论需求 ----
    print("\n" + "-" * 50)
    print("1.2 第5年末理论月服务需求（未含消费约束）")
    print("-" * 50)

    df_theory = theoretical_demand(forecasts[YEARS], df_freq)
    print(df_theory.to_string())

    # ---- 1.3 约束需求 ----
    print("\n" + "-" * 50)
    print("1.3 第5年末消费约束下月服务需求")
    print("-" * 50)

    results_by_type, df_constrained = constrained_demand(
        forecasts[YEARS], df_freq, df_price, caps, df_pop
    )

    for abbr, df_t in results_by_type:
        label_map = {"self_care": "自理老人", "semi_disabled": "半失能老人", "disabled": "失能老人"}
        print(f"\n--- {label_map[abbr]} ---")
        print(df_t.to_string())

    print("\n--- 总计（跨老人类型汇总） ---")
    print(df_constrained.to_string())

    # ---- 汇总对比 ----
    print("\n" + "=" * 70)
    print("理论需求 vs 约束需求 对比（各服务，跨全部社区加总）")
    print("=" * 70)

    svc_list = df_freq.index.tolist()
    theory_svc_totals = {}
    constrained_svc_totals = {}
    for svc in svc_list:
        # 理论：df_theory 中该服务行，各社区列求和（不含"合计"列）
        t_val = df_theory.loc[svc, COMMUNITIES].sum()
        theory_svc_totals[svc] = int(np.round(t_val))
        # 约束：df_constrained 中该服务列，各社区行求和（不含"合计"行）
        c_val = df_constrained.loc[COMMUNITIES, svc].sum()
        constrained_svc_totals[svc] = int(np.round(c_val))
    t_sum = sum(theory_svc_totals.values())
    c_sum = sum(constrained_svc_totals.values())

    compare = pd.DataFrame({
        "理论需求(次/月)": list(theory_svc_totals.values()) + [t_sum],
        "约束需求(次/月)": list(constrained_svc_totals.values()) + [c_sum],
    }, index=svc_list + ["合计"])
    compare["削减比例"] = (
        (1 - compare["约束需求(次/月)"] / compare["理论需求(次/月)"]) * 100
    ).apply(lambda x: f"{x:.1f}%")
    print(compare.to_string())

    # 诊断：各社区各老人类型的月度人均消费 vs 上限
    print("\n" + "=" * 70)
    print("消费约束诊断：人均月理论消费 vs 上限（仅显示被约束项）")
    print("=" * 70)
    y5 = forecasts[YEARS]
    type_labels = [("self_care", "自理老人", "self_care"),
                   ("semi_disabled", "半失能老人", "semi_disabled"),
                   ("disabled", "失能老人", "disabled")]
    any_constrained = False
    for abbr, label, cap_key in type_labels:
        for i, comm in enumerate(COMMUNITIES):
            count = y5.loc[y5["社区"] == comm, label].values[0]
            if count == 0:
                continue
            per_cap = y5.loc[y5["社区"] == comm, "月收入"].values[0] if "月收入" in y5.columns else df_pop.loc[df_pop["community"] == comm, "monthly_income"].values[0]
            per_cap = per_cap * caps[cap_key]
            per_cost = sum(
                count * df_freq.loc[svc, abbr] * df_price.loc[svc, "revenue"] / count
                for svc in svc_list
            )
            if per_cost > per_cap:
                any_constrained = True
                chn = {"self_care": "自理", "semi_disabled": "半失能", "disabled": "失能"}
                print(f"  {comm}小区 {chn[abbr]}老人: "
                      f"人均月消费{per_cost:.0f}元 > 上限{per_cap:.0f}元, "
                      f"削减至{per_cap / per_cost * 100:.1f}%")
    if not any_constrained:
        print("  （所有老人类型的理论消费均未超过上限，无需约束削减）")
    print()

    print("✓ 问题1全部计算完成。")
