def fuse_spans(detections: list[dict]) -> list[dict]:
    """Merge overlapping detections; prefer structured regex category on conflicts."""
    ordered = sorted(detections, key=lambda item: (item["start"], item["end"]))
    fused: list[dict] = []
    for current in ordered:
        if not fused or current["start"] >= fused[-1]["end"]:
            fused.append(dict(current))
            continue
        previous = fused[-1]
        previous["end"] = max(previous["end"], current["end"])
        if current["source"] == "regex" and previous["source"] != "regex":
            previous["entity_type"] = current["entity_type"]
        previous["confidence"] = max(previous["confidence"], current["confidence"])
        previous["source"] = "fused" if previous["source"] != current["source"] else previous["source"]
    return fused
