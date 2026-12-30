"""
数据加载模块 — 读取所有附件Excel，返回标准化DataFrame。
所有路径用正斜杠，编码UTF-8。
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

# The contest attachments are not redistributed with this repository.
# Put the five original .xlsx files under <repo>/data/ before running.
BASE = Path(__file__).resolve().parent.parent / "data"


def load_population():
    """附件1: 人口与老人结构 + 转移概率"""
    df_pop = pd.read_excel(
        os.path.join(BASE, "附件1：小区基础数据.xlsx"),
        sheet_name="人口与老人结构", header=1
    )
    # Excel列名有前后空格，用str.strip统一清理
    df_pop.columns = [c.strip() if isinstance(c, str) else c for c in df_pop.columns]
    cols = {
        "小区编号": "community",
        "总人口": "total_pop",
        "60+老人数": "elderly_total",
        "自理老人": "self_care",
        "半失能老人": "semi_disabled",
        "失能老人": "disabled",
        "人均月收入(元)": "monthly_income",
    }
    df_pop = df_pop.rename(columns=cols)[list(cols.values())]

    df_prob = pd.read_excel(
        os.path.join(BASE, "附件1：小区基础数据.xlsx"),
        sheet_name="转移概率", header=1
    )
    p_SH = df_prob.loc[df_prob.iloc[:, 0].str.contains("自理.*半失能"), df_prob.columns[1]].values[0]
    p_HD = df_prob.loc[df_prob.iloc[:, 0].str.contains("半失能.*失能"), df_prob.columns[1]].values[0]
    return df_pop, float(p_SH), float(p_HD)


def load_service_demand():
    """附件2: 服务需求数据（3张表）"""
    df_freq = pd.read_excel(
        os.path.join(BASE, "附件2：服务需求数据.xlsx"),
        sheet_name="每位老人月均服务需求次数", header=1
    )
    freq_cols = {"服务项目": "service", "自理": "self_care", "半自理": "semi_disabled", "失能": "disabled"}
    df_freq = df_freq.rename(columns=freq_cols)[list(freq_cols.values())]
    df_freq = df_freq.set_index("service")

    df_price = pd.read_excel(
        os.path.join(BASE, "附件2：服务需求数据.xlsx"),
        sheet_name="服务营收及支出", header=1
    )
    df_price.columns = [c.strip() if isinstance(c, str) else c for c in df_price.columns]
    # 映射: 服务项目/单次服务营收（元）/单次服务直接支出（元）（基准价格）
    revenue_col = [c for c in df_price.columns if "营收" in c][0]
    cost_col = [c for c in df_price.columns if "支出" in c or "基准价格" in c][0]
    price_cols = {"服务项目": "service", revenue_col: "revenue", cost_col: "cost"}
    df_price = df_price.rename(columns=price_cols)[list(price_cols.values())]
    # 紧急救助: "0（公益免费）" → 0
    df_price["revenue"] = df_price["revenue"].apply(
        lambda x: float(str(x).split("（")[0]) if isinstance(x, str) and "公益" in str(x) else float(x)
    )
    df_price["cost"] = df_price["cost"].astype(float)
    df_price = df_price.set_index("service")

    df_cap = pd.read_excel(
        os.path.join(BASE, "附件2：服务需求数据.xlsx"),
        sheet_name="月服务消费上限", header=None, skiprows=1
    )
    caps = {}
    for _, row in df_cap.iterrows():
        if pd.isna(row.iloc[0]) or pd.isna(row.iloc[1]):
            continue
        label = str(row.iloc[0]).strip()
        val_str = str(row.iloc[1]).replace("≤", "").replace("%", "").strip()
        if "自理" in label:
            caps["self_care"] = float(val_str) / 100
        elif "半失能" in label:
            caps["semi_disabled"] = float(val_str) / 100
        elif "失能" in label:
            caps["disabled"] = float(val_str) / 100
    return df_freq, df_price, caps


def load_cost():
    """附件3: 服务站建设与运营成本"""
    df = pd.read_excel(
        os.path.join(BASE, "附件3：服务站建设与运营成本.xlsx"),
        sheet_name="服务站建设与运营成本", header=1
    )
    cols = {
        "站点规模": "scale",
        "一次性建设成本（万元）": "build_cost_wan",
        "日均固定管理成本（元/日）": "daily_mgmt",
        "日最大服务人次": "max_daily_cap",
    }
    df = df.rename(columns=cols)[list(cols.values())].dropna(subset=["scale"])
    return df.set_index("scale")


def load_distance():
    """附件4: 小区间距离矩阵"""
    df = pd.read_excel(
        os.path.join(BASE, "附件4：小区间距离矩阵.xlsx"),
        sheet_name="小区间距离矩阵", header=1
    )
    df = df.rename(columns={df.columns[0]: "from"}).set_index("from")
    df.index.name = "from"
    df.columns.name = "to"
    return df


def load_satisfaction():
    """附件5: 满意度评分规则"""
    # 返回离散评分规则
    dist_rules = {
        (0, 300): 1.00,
        (300, 500): 0.90,
        (500, 650): 0.75,
        (650, 1000): 0.60,
    }
    util_rules = {
        (0.0, 0.60): 1.00,
        (0.60, 0.75): 0.93,
        (0.75, 0.85): 0.85,
        (0.85, 0.95): 0.72,
        (0.95, 1.00): 0.60,
    }
    weights = {"distance": 0.2, "response": 0.3, "price": 0.5}
    return dist_rules, util_rules, weights
