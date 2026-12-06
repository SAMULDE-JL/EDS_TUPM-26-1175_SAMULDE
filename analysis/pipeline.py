from pathlib import Path
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "Machine_ID",
    "Operation_Mode",
    "Fault_Type",
    "Temperature_C",
    "Vibration_mm_s",
    "Pressure_bar",
    "Humidity_%",
    "Energy_Consumption_kWh",
    "Machine_Speed_RPM",
    "Downtime_Minutes",
    "Throughput_units_hr",
    "Product_Quality_Score",
    "Reject_Rate_%",
    "Target_Class",
]

CORE_METRICS = [
    "Temperature_C",
    "Vibration_mm_s",
    "Pressure_bar",
    "Energy_Consumption_kWh",
    "Machine_Speed_RPM",
    "Throughput_units_hr",
]

TARGET_MACHINE_ID = "MCH_37"
UNIQUE_FILTER_EXPR = f'Machine_ID == "{TARGET_MACHINE_ID}"'


def load_manufacturing_data(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset file not found at: {csv_path}")

    df = pd.read_csv(csv_path)
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required dataset columns: {missing_cols}")

    return df


def standardize_and_filter(df: pd.DataFrame, machine_id: str = TARGET_MACHINE_ID) -> tuple[pd.DataFrame, dict]:
    working = df.copy()
    raw_rows = len(working)

    working["Machine_ID"] = working["Machine_ID"].astype(str).str.strip()
    working["Operation_Mode"] = working["Operation_Mode"].astype(str).str.strip()
    working["Target_Class"] = working["Target_Class"].astype(str).str.strip()
    working["Fault_Type"] = working["Fault_Type"].fillna("No_Fault").astype(str).str.strip()

    numeric_cols = [
        "Temperature_C",
        "Vibration_mm_s",
        "Pressure_bar",
        "Humidity_%",
        "Energy_Consumption_kWh",
        "Machine_Speed_RPM",
        "Downtime_Minutes",
        "Throughput_units_hr",
        "Product_Quality_Score",
        "Reject_Rate_%",
    ]
    for col in numeric_cols:
        working[col] = pd.to_numeric(working[col], errors="coerce")

    filtered = working[working["Machine_ID"] == machine_id].copy()
    if filtered.empty:
        raise ValueError(f"Filter '{UNIQUE_FILTER_EXPR}' returned 0 rows.")

    meta = {
        "raw_rows": raw_rows,
        "filtered_before_clean": len(filtered),
        "filter_expr": f'Machine_ID == "{machine_id}"',
        "machine_id": machine_id,
    }
    return filtered, meta


def clean_subset(subset_df: pd.DataFrame, meta: dict) -> tuple[pd.DataFrame, dict]:
    cleaned = subset_df.copy()
    duplicates_removed = int(cleaned.duplicated().sum())
    if duplicates_removed > 0:
        cleaned = cleaned.drop_duplicates()

    missing_before = int(cleaned[CORE_METRICS].isna().sum().sum())
    cleaned = cleaned.dropna(subset=CORE_METRICS).copy()

    # Flag physically implausible negative values without silently dropping valid records
    non_negative_cols = [
        "Vibration_mm_s",
        "Pressure_bar",
        "Humidity_%",
        "Energy_Consumption_kWh",
        "Machine_Speed_RPM",
        "Downtime_Minutes",
        "Throughput_units_hr",
    ]
    invalid_flags = pd.Series(False, index=cleaned.index)
    for col in non_negative_cols:
        if col in cleaned.columns:
            invalid_flags = invalid_flags | (cleaned[col] < 0)

    cleaned["Invalid_Value_Flag"] = invalid_flags
    cleaned["Operating_Group"] = np.where(
        cleaned["Operation_Mode"] == "Active",
        "Active",
        "Non-Active",
    )

    if len(cleaned) < 2:
        raise ValueError("Insufficient observations remaining after cleaning (need at least 2).")

    cleaning_summary = {
        **meta,
        "duplicates_removed": duplicates_removed,
        "missing_metric_values_dropped": missing_before,
        "invalid_range_flagged": int(invalid_flags.sum()),
        "clean_rows": len(cleaned),
    }
    return cleaned, cleaning_summary


def compute_outlier_statistics(cleaned_df: pd.DataFrame, ddof: int = 1) -> tuple[list[dict], dict]:
    summary_rows = []
    total_outliers = 0
    total_cells = len(cleaned_df) * len(CORE_METRICS)

    for mode, mode_df in cleaned_df.groupby("Operation_Mode", sort=True):
        for metric in CORE_METRICS:
            values = mode_df[metric].to_numpy(dtype=float)
            n = len(values)
            if n == 0:
                continue

            q1 = float(np.percentile(values, 25))
            median = float(np.percentile(values, 50))
            q3 = float(np.percentile(values, 75))
            iqr = q3 - q1
            lower_fence = q1 - 1.5 * iqr
            upper_fence = q3 + 1.5 * iqr

            outlier_mask = (values < lower_fence) | (values > upper_fence)
            outlier_count = int(np.sum(outlier_mask))
            total_outliers += outlier_count

            mean_val = float(np.mean(values))
            std_val = float(np.std(values, ddof=ddof)) if n > ddof else 0.0
            var_val = float(np.var(values, ddof=ddof)) if n > ddof else 0.0

            if std_val > 0 and n > 2:
                centered = (values - mean_val) / std_val
                skew_val = float(np.mean(centered**3))
            else:
                skew_val = 0.0

            summary_rows.append(
                {
                    "operation_mode": mode,
                    "metric": metric,
                    "count": n,
                    "mean": round(mean_val, 4),
                    "median": round(median, 4),
                    "std": round(std_val, 4),
                    "variance": round(var_val, 4),
                    "iqr": round(iqr, 4),
                    "skewness": round(skew_val, 4),
                    "lower_fence": round(lower_fence, 4),
                    "upper_fence": round(upper_fence, 4),
                    "outliers": outlier_count,
                }
            )

    # Group comparison: Active vs Non-Active
    group_comparison = []
    for grp_name, grp_df in cleaned_df.groupby("Operating_Group", sort=True):
        group_comparison.append(
            {
                "group": grp_name,
                "count": int(len(grp_df)),
                "temp_mean": round(float(np.mean(grp_df["Temperature_C"])), 3),
                "vibration_mean": round(float(np.mean(grp_df["Vibration_mm_s"])), 3),
                "energy_mean": round(float(np.mean(grp_df["Energy_Consumption_kWh"])), 3),
                "throughput_mean": round(float(np.mean(grp_df["Throughput_units_hr"])), 3),
            }
        )

    # Correlation matrix among core metrics
    corr_df = cleaned_df[CORE_METRICS].corr(method="pearson").round(4)

    overall_pct = round((total_outliers / total_cells) * 100, 2) if total_cells > 0 else 0.0
    mode_counts = cleaned_df["Operation_Mode"].value_counts().to_dict()

    stats_bundle = {
        "summary_rows": summary_rows,
        "group_comparison": group_comparison,
        "correlation_matrix": corr_df.to_dict(),
        "mode_counts": mode_counts,
        "total_outliers": total_outliers,
        "overall_outlier_pct": overall_pct,
        "ddof": ddof,
    }
    return summary_rows, stats_bundle


def export_pipeline_outputs(
    cleaned_df: pd.DataFrame,
    summary_rows: list[dict],
    group_comparison: list[dict],
    tables_dir: Path,
    data_dir: Path,
) -> None:
    tables_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    cleaned_df.to_csv(data_dir / "cleaned_mch37_subset.csv", index=False)
    pd.DataFrame(summary_rows).to_csv(tables_dir / "ind04_outlier_summary.csv", index=False)
    pd.DataFrame(group_comparison).to_csv(tables_dir / "ind04_group_comparison.csv", index=False)


def run_outlier_pipeline(
    csv_path: Path,
    tables_dir: Path | None = None,
    data_dir: Path | None = None,
    machine_id: str = TARGET_MACHINE_ID,
) -> dict:
    raw_df = load_manufacturing_data(csv_path)
    subset_df, meta = standardize_and_filter(raw_df, machine_id=machine_id)
    cleaned_df, cleaning_summary = clean_subset(subset_df, meta)
    _, stats_bundle = compute_outlier_statistics(cleaned_df, ddof=1)

    if tables_dir is not None and data_dir is not None:
        export_pipeline_outputs(
            cleaned_df=cleaned_df,
            summary_rows=stats_bundle["summary_rows"],
            group_comparison=stats_bundle["group_comparison"],
            tables_dir=tables_dir,
            data_dir=data_dir,
        )

    return {
        "df_clean": cleaned_df,
        "cleaning_summary": cleaning_summary,
        "raw_rows": cleaning_summary["raw_rows"],
        "clean_rows": cleaning_summary["clean_rows"],
        "filter_expr": cleaning_summary["filter_expr"],
        **stats_bundle,
    }