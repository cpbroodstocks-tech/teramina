"""Compare recorded values on shared culture days without filling missing values."""

COMPARISON_VERSION = "cycle-comparison-v1"


def comparison_period(left_records, right_records, request):
    ranges = []
    for records, cycle_id in ((left_records, request.left_cycle_id), (right_records, request.right_cycle_id)):
        days = [row["doc"] for row in records if row["cycle_id"] == cycle_id]
        if not days:
            raise ValueError("Cycle is not present in this dataset")
        ranges.append((min(days), max(days)))
    overlap_start = max(bounds[0] for bounds in ranges)
    overlap_end = min(bounds[1] for bounds in ranges)
    if overlap_start > overlap_end:
        raise ValueError("Cycles have no overlapping culture-day range")
    start = request.start_day if request.start_day is not None else overlap_start
    end = request.end_day if request.end_day is not None else overlap_end
    if start < overlap_start or end > overlap_end or start > end:
        raise ValueError(f"Choose a range within the shared culture days {overlap_start}–{overlap_end}")
    return {"start_day": start, "end_day": end}


def compare_cycle_reviews(left, right):
    if left["period"] != right["period"] or left["measured_only"] != right["measured_only"]:
        raise ValueError("Comparison reviews must use the same range and measurement filter")
    sides = [{row["doc"]: {**row["abw_g"], "record_id": row["record_id"], "day_source": row["day_source"]}
              for row in review["observations"] if row["abw_g"]["included"]} for review in (left, right)]
    paired = [{"doc": day, "left": sides[0][day], "right": sides[1][day],
               "difference_g": sides[1][day]["value"] - sides[0][day]["value"]}
              for day in sorted(sides[0].keys() & sides[1].keys())]
    elapsed = paired[-1]["doc"] - paired[0]["doc"] if len(paired) >= 2 else None
    changes = {side: paired[-1][side]["value"] - paired[0][side]["value"] if elapsed else None
               for side in ("left", "right")}
    difference = changes["right"] - changes["left"] if elapsed else None
    weight = {"matched_days": len(paired), "first_day": paired[0]["doc"] if paired else None,
              "last_day": paired[-1]["doc"] if paired else None, "elapsed_days": elapsed,
              "left_change_g": changes["left"], "right_change_g": changes["right"],
              "difference_in_change_g": difference,
              "left_average_daily_change_g": changes["left"] / elapsed if elapsed else None,
              "right_average_daily_change_g": changes["right"] / elapsed if elapsed else None,
              "difference_in_average_daily_change_g": difference / elapsed if elapsed else None,
              "last_difference_g": paired[-1]["difference_g"] if paired else None,
              "left_unmatched_days": len(sides[0]) - len(paired), "right_unmatched_days": len(sides[1]) - len(paired)}
    complete_feed = all(review["feed"]["complete_daily_coverage"] for review in (left, right))
    feed = {"comparable": complete_feed,
            "difference_kg": right["feed"]["total_kg"] - left["feed"]["total_kg"] if complete_feed else None,
            "reason": "Both sides declare daily feed with complete included coverage of the shared period." if complete_feed else
                      "Feed difference requires daily entries and complete included coverage on both sides of the shared period."}
    limitations = ["Differences are right minus left and describe recorded values, not biological performance or causal effects.",
                   "Culture-day alignment does not control for stocking, pond conditions, management or other differences.",
                   "Weight changes use the first and last common included days; no values are interpolated or filled in."]
    if len(paired) < 2:
        limitations.append("Fewer than two common included weight days: weight-change differences are unavailable.")
    if any(weight[f"{side}_unmatched_days"] for side in ("left", "right")):
        limitations.append("Unmatched weight days are excluded from paired calculations; inspect each saved cycle review for all records.")
    if paired and (paired[0]["doc"] != left["period"]["start_day"] or paired[-1]["doc"] != left["period"]["end_day"]):
        limitations.append("Common weight endpoints do not cover the full requested period; contributing days are reported separately.")
    if not complete_feed:
        limitations.append(feed["reason"] + " Partial sums in the side reviews are not compared.")
    for side, review in (("Left", left), ("Right", right)):
        limitations.extend(f"{side}: {text}" for text in review["limitations"])
    return {"version": COMPARISON_VERSION, "period": dict(left["period"]), "measured_only": left["measured_only"],
            "weight": weight, "paired_weights": paired, "feed": feed, "limitations": limitations}
