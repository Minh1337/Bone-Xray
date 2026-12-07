"""Unit tests for BTXRD metadata leakage audit and leak-free feature partitioning."""
import json
import pandas as pd

from bonescope.validation import META_COLS
from tools.analyze_btxrd_metadata_leakage import (
    LEAK_FREE_COLS,
    LEAKY_TUMOR_LOCATION_COLS,
    audit_schema_leakage,
    unpack_metadata_frame,
)


def _row(label, updates):
    meta = {k: 0 for k in META_COLS}
    meta.update({"age": 25, "gender": "M", "lower limb": 1, "frontal": 1})
    meta.update(updates)
    return {"ground_truth": label, "metadata_json": json.dumps(meta)}


def test_feature_partition_covers_all_22_metadata_columns_disjointly():
    assert len(LEAKY_TUMOR_LOCATION_COLS) == 14
    assert len(LEAK_FREE_COLS) == 8
    assert set(LEAKY_TUMOR_LOCATION_COLS).isdisjoint(LEAK_FREE_COLS)
    assert set(LEAKY_TUMOR_LOCATION_COLS) | set(LEAK_FREE_COLS) == set(META_COLS)


def test_audit_schema_leakage_detects_deterministic_no_tumor_and_shortcuts():
    df = pd.DataFrame([
        _row("no-tumor", {}),
        _row("no-tumor", {"upper limb": 1, "lower limb": 0}),
        _row("osteochondroma", {"femur": 1}),
        _row("synovial osteochondroma", {"knee-joint": 1}),
        _row("multiple osteochondromas", {"femur": 1, "tibia": 1}),
    ])
    meta = unpack_metadata_frame(df)
    result = audit_schema_leakage(df, meta)

    assert result["no_tumor_vs_tumor_rule"]["perfect_binary_separation"] is True
    assert result["no_tumor_vs_tumor_rule"]["no_tumor_matching_rule"] == 2
    assert result["no_tumor_vs_tumor_rule"]["tumor_with_ge1_specific_site"] == 3
    assert result["synovial_osteochondroma_joint_shortcut"]["recall_of_joint_flag"] == 1.0
    assert result["synovial_osteochondroma_joint_shortcut"]["precision_of_joint_only_rule"] == 1.0
    assert result["multiple_osteochondromas_multibone_shortcut"]["recall_of_ge2_bones"] == 1.0
    assert result["multiple_osteochondromas_multibone_shortcut"]["precision_of_ge2_bones"] == 1.0
