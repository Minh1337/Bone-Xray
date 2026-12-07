"""Reproducible audit of BTXRD metadata target leakage, metadata-only baselines,
and image-counterfactual probes on the deployed BoneScope checkpoint.

IMPORTANT SCOPE & LIMITATIONS:
- All BTXRD rows have `partition=unassigned` and `independent_of_checkpoint_training=false`.
- Metrics produced here are IN-SOURCE DIAGNOSTIC / ABLATION findings for educational
  analysis only (`answer_ready=false`). They do NOT represent external clinical validation.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from bonescope.inference import Predictor
from bonescope.validation import META_COLS
from tools.evaluate_xray_checkpoint import (
    compute_classification_metrics,
    select_stratified_sample,
    sha256_file,
)


BONE_COLS = (
    "hand", "ulna", "radius", "humerus", "foot",
    "tibia", "fibula", "femur", "hip bone",
)
JOINT_COLS = (
    "ankle-joint", "knee-joint", "hip-joint", "elbow-joint", "shoulder-joint",
)
LEAKY_TUMOR_LOCATION_COLS = BONE_COLS + JOINT_COLS
COARSE_REGION_COLS = ("upper limb", "lower limb", "pelvis")
VIEW_COLS = ("frontal", "lateral", "oblique")
LEAK_FREE_COLS = ("age", "gender") + COARSE_REGION_COLS + VIEW_COLS
LABELS = [
    "no-tumor", "osteochondroma", "multiple osteochondromas",
    "simple bone cyst", "giant cell tumor", "osteofibroma",
    "synovial osteochondroma", "other bt", "osteosarcoma", "other mt",
]
TUMOR_LABELS = [label for label in LABELS if label != "no-tumor"]


def unpack_metadata_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Parse `metadata_json` column into a clean DataFrame aligned with META_COLS."""
    records = [json.loads(raw) for raw in df["metadata_json"]]
    meta = pd.DataFrame(records)[META_COLS].copy()
    meta["gender"] = (meta["gender"].astype(str).str.strip().str.upper() == "M").astype(np.float32)
    for col in META_COLS:
        if col != "gender":
            meta[col] = pd.to_numeric(meta[col], errors="raise").astype(np.float32)
    return meta


def audit_schema_leakage(df: pd.DataFrame, meta: pd.DataFrame) -> dict:
    """Measure deterministic/near-deterministic relationships between BTXRD metadata and labels."""
    sum_bones = meta[list(BONE_COLS)].sum(axis=1)
    sum_joints = meta[list(JOINT_COLS)].sum(axis=1)
    sum_specific = sum_bones + sum_joints
    y = df["ground_truth"].reset_index(drop=True)

    is_nt = y == "no-tumor"
    nt_total = int(is_nt.sum())
    tu_total = int((~is_nt).sum())
    nt_zero_specific = int((is_nt & (sum_specific == 0)).sum())
    tu_pos_specific = int(((~is_nt) & (sum_specific > 0)).sum())

    is_syn = y == "synovial osteochondroma"
    syn_total = int(is_syn.sum())
    syn_has_joint = int((is_syn & (sum_joints > 0)).sum())
    syn_joint_only = int((is_syn & (sum_bones == 0) & (sum_joints > 0)).sum())
    all_joint_rows = int((sum_joints > 0).sum())
    all_joint_only_rows = int(((sum_bones == 0) & (sum_joints > 0)).sum())

    is_mo = y == "multiple osteochondromas"
    mo_total = int(is_mo.sum())
    mo_ge2_bones = int((is_mo & (sum_bones >= 2)).sum())
    all_ge2_bones = int((sum_bones >= 2).sum())

    per_class = {}
    for label in LABELS:
        mask = y == label
        count = int(mask.sum())
        per_class[label] = {
            "count": count,
            "zero_specific_bone_and_joint": int((mask & (sum_specific == 0)).sum()),
            "has_joint_flag": int((mask & (sum_joints > 0)).sum()),
            "single_bone_no_joint": int((mask & (sum_bones == 1) & (sum_joints == 0)).sum()),
            "multi_bone_ge_2": int((mask & (sum_bones >= 2)).sum()),
        }

    return {
        "labeled_rows": int(len(df)),
        "no_tumor_vs_tumor_rule": {
            "rule": "sum(14 specific bone/joint columns) == 0 => no-tumor",
            "no_tumor_total": nt_total,
            "no_tumor_matching_rule": nt_zero_specific,
            "no_tumor_rate": round(nt_zero_specific / nt_total, 6) if nt_total else 0.0,
            "tumor_total": tu_total,
            "tumor_with_ge1_specific_site": tu_pos_specific,
            "tumor_rate": round(tu_pos_specific / tu_total, 6) if tu_total else 0.0,
            "perfect_binary_separation": (nt_zero_specific == nt_total) and (tu_pos_specific == tu_total),
        },
        "synovial_osteochondroma_joint_shortcut": {
            "class_total": syn_total,
            "with_joint_flag": syn_has_joint,
            "recall_of_joint_flag": round(syn_has_joint / syn_total, 4) if syn_total else 0.0,
            "all_rows_with_joint_flag": all_joint_rows,
            "precision_of_joint_flag": round(syn_has_joint / all_joint_rows, 4) if all_joint_rows else 0.0,
            "with_joint_only_no_bone": syn_joint_only,
            "all_rows_with_joint_only_no_bone": all_joint_only_rows,
            "precision_of_joint_only_rule": (
                round(syn_joint_only / all_joint_only_rows, 4) if all_joint_only_rows else 0.0
            ),
        },
        "multiple_osteochondromas_multibone_shortcut": {
            "class_total": mo_total,
            "with_ge2_bones": mo_ge2_bones,
            "recall_of_ge2_bones": round(mo_ge2_bones / mo_total, 4) if mo_total else 0.0,
            "all_rows_with_ge2_bones": all_ge2_bones,
            "precision_of_ge2_bones": round(mo_ge2_bones / all_ge2_bones, 4) if all_ge2_bones else 0.0,
        },
        "per_class_site_patterns": per_class,
    }


def _tumor_only_summary(metrics: dict) -> dict:
    """Extract 9-class tumor-only accuracy and Macro-F1 from a 10-class metrics block."""
    per_class = metrics["per_class"]
    tumor_tp = sum(per_class[label]["tp"] for label in TUMOR_LABELS)
    tumor_support = sum(per_class[label]["support"] for label in TUMOR_LABELS)
    tumor_f1s = [per_class[label]["f1"] for label in TUMOR_LABELS]
    return {
        "tumor_sample_count": tumor_support,
        "tumor_top1_accuracy": round(tumor_tp / tumor_support, 4) if tumor_support else 0.0,
        "tumor_9class_macro_f1": round(sum(tumor_f1s) / len(tumor_f1s), 4) if tumor_f1s else 0.0,
    }


def evaluate_metadata_only_baselines(df: pd.DataFrame, meta: pd.DataFrame, *, seed: int = 20261031, n_splits: int = 5) -> dict:
    """Run grouped stratified CV for metadata-only classifiers (full 22 vs leak-free 8 features)."""
    y = df["ground_truth"].to_numpy()
    groups = df["sha256"].to_numpy()
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = list(splitter.split(meta, y, groups))

    feature_sets = {
        "full_22_metadata_with_tumor_locations": list(META_COLS),
        "leak_free_8_metadata_no_tumor_locations": list(LEAK_FREE_COLS),
    }
    models = {
        "random_forest": lambda cols: RandomForestClassifier(
            n_estimators=200, random_state=seed, n_jobs=-1
        ),
        "logistic_regression_balanced": lambda cols: Pipeline([
            ("scale", ColumnTransformer([("age", StandardScaler(), ["age"])], remainder="passthrough")),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
        ]),
    }

    results = {}
    for fs_name, cols in feature_sets.items():
        X = meta[cols]
        results[fs_name] = {"feature_count": len(cols), "features": cols, "models": {}}
        for model_name, factory in models.items():
            y_pred1 = np.empty(len(y), dtype=object)
            y_pred3 = [None] * len(y)
            for train_idx, val_idx in folds:
                clf = factory(cols)
                clf.fit(X.iloc[train_idx], y[train_idx])
                classes = list(clf.classes_)
                probs = clf.predict_proba(X.iloc[val_idx])
                for offset, row_idx in enumerate(val_idx):
                    order = np.argsort(probs[offset])[::-1]
                    y_pred1[row_idx] = classes[order[0]]
                    y_pred3[row_idx] = [classes[i] for i in order[:3]]
            metrics = compute_classification_metrics(y.tolist(), y_pred1.tolist(), y_pred3, LABELS)
            metrics["tumor_only_summary"] = _tumor_only_summary(metrics)
            results[fs_name]["models"][model_name] = metrics
    return results


@torch.inference_mode()
def run_checkpoint_counterfactual_probes(
    df: pd.DataFrame,
    source_root: Path,
    model_dir: Path,
    *,
    per_class: int = 25,
    seed: int = 20261031,
    device: str = "auto",
) -> dict:
    """Compare deployed Swin checkpoint under real vs black vs noise images and zeroed tumor locations."""
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    sample = select_stratified_sample(df, per_class=per_class, seed=seed)
    predictor = Predictor(model_dir, device=device)

    rng = np.random.default_rng(seed)
    black_arr = np.zeros((448, 448, 3), dtype=np.uint8)
    noise_arr = rng.integers(0, 256, size=(448, 448, 3), dtype=np.uint8)
    x_black = predictor.transform(image=black_arr)["image"].unsqueeze(0).to(predictor.device)
    x_noise = predictor.transform(image=noise_arr)["image"].unsqueeze(0).to(predictor.device)

    y_true = []
    buckets = {
        "real_image_true_metadata": {"top1": [], "top3": []},
        "black_image_true_metadata": {"top1": [], "top3": []},
        "noise_image_true_metadata": {"top1": [], "top3": []},
        "real_image_tumor_locations_zeroed": {"top1": [], "top3": []},
    }
    tumor_flipped_to_no_tumor = 0
    tumor_total = 0

    for _, row in sample.iterrows():
        truth = row["ground_truth"]
        meta_dict = json.loads(row["metadata_json"])
        meta_zero_loc = dict(meta_dict)
        for col in LEAKY_TUMOR_LOCATION_COLS:
            meta_zero_loc[col] = 0

        img_path = source_root / row["relative_path"]
        with Image.open(img_path) as im:
            img_arr = np.array(im.convert("RGB"))
        x_real = predictor.transform(image=img_arr)["image"].unsqueeze(0).to(predictor.device)
        m_true = torch.from_numpy(predictor.processor.transform(pd.DataFrame([meta_dict]))).to(predictor.device)
        m_zero_loc = torch.from_numpy(predictor.processor.transform(pd.DataFrame([meta_zero_loc]))).to(predictor.device)

        runs = {
            "real_image_true_metadata": predictor.model(x_real, m_true)["flat"].softmax(1)[0].cpu().tolist(),
            "black_image_true_metadata": predictor.model(x_black, m_true)["flat"].softmax(1)[0].cpu().tolist(),
            "noise_image_true_metadata": predictor.model(x_noise, m_true)["flat"].softmax(1)[0].cpu().tolist(),
            "real_image_tumor_locations_zeroed": predictor.model(x_real, m_zero_loc)["flat"].softmax(1)[0].cpu().tolist(),
        }
        y_true.append(truth)
        for name, probs in runs.items():
            ranked = sorted(zip(predictor.labels, probs), key=lambda item: item[1], reverse=True)
            buckets[name]["top1"].append(ranked[0][0])
            buckets[name]["top3"].append([label for label, _ in ranked[:3]])
        if truth != "no-tumor":
            tumor_total += 1
            if buckets["real_image_tumor_locations_zeroed"]["top1"][-1] == "no-tumor":
                tumor_flipped_to_no_tumor += 1

    conditions = {}
    for name, data in buckets.items():
        m = compute_classification_metrics(y_true, data["top1"], data["top3"], LABELS)
        m["tumor_only_summary"] = _tumor_only_summary(m)
        conditions[name] = m

    return {
        "device": device,
        "sample_size": len(sample),
        "per_class": per_class,
        "seed": seed,
        "tumor_images_flipped_to_no_tumor_when_14_bone_joint_cols_zeroed": {
            "flipped_count": tumor_flipped_to_no_tumor,
            "tumor_total": tumor_total,
            "flip_rate": round(tumor_flipped_to_no_tumor / tumor_total, 4) if tumor_total else 0.0,
        },
        "conditions": conditions,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Analyze BTXRD metadata target leakage and baselines.")
    parser.add_argument("--manifest", type=Path,
                        default=ROOT / "data/external_datasets/BTXRD/reference/manifest.csv")
    parser.add_argument("--source-root", type=Path,
                        default=ROOT / "data/external_datasets/BTXRD/reference/source")
    parser.add_argument("--model-dir", type=Path, default=ROOT / "model")
    parser.add_argument("--per-class", type=int, default=25)
    parser.add_argument("--seed", type=int, default=20261031)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    df = pd.read_csv(args.manifest)
    valid = df[(df["ground_truth_status"] == "ok") & (df["metadata_status"] == "ok")].reset_index(drop=True)
    meta = unpack_metadata_frame(valid)

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "in_source_metadata_leakage_diagnostic_and_baseline_not_external_validation",
        "answer_ready": False,
        "independent_of_checkpoint_training": False,
        "inputs": {
            "manifest": str(args.manifest.relative_to(ROOT).as_posix()) if args.manifest.is_relative_to(ROOT) else str(args.manifest),
            "manifest_sha256": sha256_file(args.manifest),
            "checkpoint_sha256": sha256_file(args.model_dir / "best_model.pt"),
            "script_sha256": sha256_file(Path(__file__)),
        },
        "schema_leakage_audit": audit_schema_leakage(valid, meta),
        "metadata_only_grouped_cv_baselines": evaluate_metadata_only_baselines(
            valid, meta, seed=args.seed, n_splits=5
        ),
        "checkpoint_counterfactual_probes": run_checkpoint_counterfactual_probes(
            df, args.source_root, args.model_dir,
            per_class=args.per_class, seed=args.seed, device=args.device,
        ),
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "OK",
        "output": str(args.output),
        "perfect_no_tumor_separation": report["schema_leakage_audit"]["no_tumor_vs_tumor_rule"]["perfect_binary_separation"],
        "rf_full22_top1": report["metadata_only_grouped_cv_baselines"]["full_22_metadata_with_tumor_locations"]["models"]["random_forest"]["top1_accuracy"],
        "rf_full22_macro_f1": report["metadata_only_grouped_cv_baselines"]["full_22_metadata_with_tumor_locations"]["models"]["random_forest"]["macro_f1"],
        "rf_leakfree8_top1": report["metadata_only_grouped_cv_baselines"]["leak_free_8_metadata_no_tumor_locations"]["models"]["random_forest"]["top1_accuracy"],
        "rf_leakfree8_macro_f1": report["metadata_only_grouped_cv_baselines"]["leak_free_8_metadata_no_tumor_locations"]["models"]["random_forest"]["macro_f1"],
        "swin_real_top1": report["checkpoint_counterfactual_probes"]["conditions"]["real_image_true_metadata"]["top1_accuracy"],
        "swin_black_top1": report["checkpoint_counterfactual_probes"]["conditions"]["black_image_true_metadata"]["top1_accuracy"],
        "swin_noise_top1": report["checkpoint_counterfactual_probes"]["conditions"]["noise_image_true_metadata"]["top1_accuracy"],
        "tumor_flipped_to_no_tumor_rate": report["checkpoint_counterfactual_probes"]["tumor_images_flipped_to_no_tumor_when_14_bone_joint_cols_zeroed"]["flip_rate"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
