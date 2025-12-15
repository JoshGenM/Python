// This is the code which is required for Power Queries Run Python Script.
//It formats the equipment into Equipment with triggered, cleared and duration
import pandas as pd

df = dataset.copy()

df.rename(
    columns={
        "dt_triggered": "alarm_trigger",
        "dt_cleared": "alarm_cleared"
    },
    inplace=True
)


# Ensure both columns are datetime
df["alarm_trigger"] = pd.to_datetime(df["alarm_trigger"], errors="coerce")
df["alarm_cleared"] = pd.to_datetime(df["alarm_cleared"], errors="coerce")


def build_daily_equipment_timeline(
    df,
    op_start_time="05:00",
    op_end_time="11:00"
):
    df = df.copy().sort_values(["equipment_id", "alarm_trigger"])

    merged_down = []
    for eq, g in df.groupby("equipment_id"):
        current_start = current_end = None
        for _, r in g.iterrows():
            start, end = r["alarm_trigger"], r["alarm_cleared"]
            end = pd.Timestamp.max if pd.isna(end) else end
            if current_start is None:
                current_start, current_end = start, end
            elif start <= current_end:
                current_end = max(current_end, end)
            else:
                merged_down.append([eq, current_start, current_end])
                current_start, current_end = start, end
        if current_start is not None:
            merged_down.append([eq, current_start, current_end])

    down_df = pd.DataFrame(
        merged_down, columns=["equipment_id", "down_start", "down_end"]
    )

    daily_down = []
    for _, r in down_df.iterrows():
        eq, start, end = r
        day = start.normalize()
        while day <= end.normalize():
            op_day_start = pd.Timestamp(f"{day.date()} {op_start_time}")
            op_day_end = (
                pd.Timestamp(f"{day.date()} {op_end_time}")
                if op_end_time != "24:00"
                else day + pd.Timedelta(days=1)
            )
            interval_start = max(start, op_day_start)
            interval_end = min(end, op_day_end)
            if interval_start < interval_end:
                daily_down.append([
                    eq, day.date(), "DOWN",
                    interval_start, interval_end,
                    (interval_end - interval_start).total_seconds()
                ])
            day += pd.Timedelta(days=1)

    daily_down_df = pd.DataFrame(
        daily_down,
        columns=[
            "equipment_id", "date", "state",
            "start_time", "end_time", "duration_seconds"
        ]
    )

    daily_active = []
    for (eq, date), g in daily_down_df.groupby(["equipment_id", "date"]):
        day_start = pd.Timestamp(f"{date} {op_start_time}")
        day_end = (
            pd.Timestamp(f"{date} {op_end_time}")
            if op_end_time != "24:00"
            else pd.Timestamp(date) + pd.Timedelta(days=1)
        )
        prev_end = day_start
        for _, r in g.sort_values("start_time").iterrows():
            if prev_end < r["start_time"]:
                daily_active.append([
                    eq, date, "ACTIVE",
                    prev_end, r["start_time"],
                    (r["start_time"] - prev_end).total_seconds()
                ])
            prev_end = r["end_time"]
        if prev_end < day_end:
            daily_active.append([
                eq, date, "ACTIVE",
                prev_end, day_end,
                (day_end - prev_end).total_seconds()
            ])

    daily_active_df = pd.DataFrame(
        daily_active,
        columns=[
            "equipment_id", "date", "state",
            "start_time", "end_time", "duration_seconds"
        ]
    )

    return (
        pd.concat([daily_down_df, daily_active_df], ignore_index=True)
        .sort_values(["equipment_id", "date", "start_time"])
        .reset_index(drop=True)
    )

result = build_daily_equipment_timeline(df)

result
