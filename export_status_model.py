import json
from pathlib import Path

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "motor_status_tree.joblib"
DATA_PATH = ROOT / "data.csv"
HEADER_PATH = ROOT / "include" / "motor_status_model.h"
DEMO_PATH = ROOT / "motor_status_demo.json"


def cpp_number(value):
    number = repr(float(value))
    return number if "." in number or "e" in number else number + ".0"


def build_demo_samples(package, data):
    model = package["model"]
    feature_names = package["features"]
    classes = [str(label) for label in model.classes_]
    predictions = model.predict(data[feature_names])

    demos = {}
    for label in classes:
        matching = data.loc[(data["status"] == label) & (predictions == label)]
        if matching.empty:
            raise ValueError(f"No correctly predicted demo row for class {label}.")
        demos[label] = {
            feature: float(value)
            for feature, value in matching.iloc[0][feature_names].items()
        }
    return demos


def build_header(package, demos):
    model = package["model"]
    feature_names = package["features"]
    classes = [str(label) for label in model.classes_]
    demo_rows = [
        [demos[label][feature] for feature in feature_names]
        for label in classes
    ]

    tree = model.tree_
    lines = [
        "#pragma once",
        "",
        "#include <stdint.h>",
        "",
        f"constexpr uint8_t kMotorStatusFeatureCount = {len(feature_names)};",
        f"constexpr uint8_t kMotorStatusClassCount = {len(classes)};",
        f"constexpr uint8_t kMotorStatusDemoCount = {len(demo_rows)};",
        f"constexpr uint16_t kMotorStatusNodeCount = {tree.node_count};",
        "",
        "struct MotorStatusTreeNode {",
        "  int8_t feature;",
        "  uint16_t left;",
        "  uint16_t right;",
        "  uint8_t prediction;",
        "  double threshold;",
        "};",
        "",
        "static const char *const kMotorStatusLabels[] = {",
    ]
    lines.extend(f'    "{label}",' for label in classes)
    lines.extend(
        [
            "};",
            "",
            "static const char *const kMotorStatusFeatureNames[] = {",
        ]
    )
    lines.extend(f'    "{name}",' for name in feature_names)
    lines.extend(
        [
            "};",
            "",
            "static const MotorStatusTreeNode kMotorStatusNodes[] = {",
        ]
    )

    for node_index in range(tree.node_count):
        feature = int(tree.feature[node_index])
        if feature < 0:
            prediction = max(
                range(len(classes)),
                key=lambda class_index: tree.value[node_index][0][class_index],
            )
            lines.append(
                f"    {{-1, 0, 0, {prediction}, 0.0}},"
            )
        else:
            lines.append(
                "    "
                f"{{{feature}, {int(tree.children_left[node_index])}, "
                f"{int(tree.children_right[node_index])}, 0, "
                f"{cpp_number(tree.threshold[node_index])}}},"
            )

    lines.extend(
        [
            "};",
            "",
            "static const double kMotorStatusDemoFeatures[][kMotorStatusFeatureCount] = {",
        ]
    )
    for row in demo_rows:
        values = ", ".join(cpp_number(value) for value in row)
        lines.append(f"    {{{values}}},")
    lines.extend(
        [
            "};",
            "",
            "static const char *const kMotorStatusDemoExpected[] = {",
        ]
    )
    lines.extend(f'    "{label}",' for label in classes)
    lines.extend(
        [
            "};",
            "",
            "static inline bool motorStatusPredict(",
            "    const double features[kMotorStatusFeatureCount],",
            "    const char **label) {",
            "  uint16_t nodeIndex = 0;",
            "  for (uint16_t visited = 0; visited < kMotorStatusNodeCount; ++visited) {",
            "    if (nodeIndex >= kMotorStatusNodeCount) {",
            "      return false;",
            "    }",
            "    const MotorStatusTreeNode &node = kMotorStatusNodes[nodeIndex];",
            "    if (node.feature < 0) {",
            "      *label = kMotorStatusLabels[node.prediction];",
            "      return true;",
            "    }",
            "    nodeIndex = features[node.feature] <= node.threshold",
            "                    ? node.left",
            "                    : node.right;",
            "  }",
            "  return false;",
            "}",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    package = joblib.load(MODEL_PATH)
    data = pd.read_csv(DATA_PATH)
    demos = build_demo_samples(package, data)
    HEADER_PATH.write_text(build_header(package, demos), encoding="utf-8")
    DEMO_PATH.write_text(
        json.dumps(demos, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Exported {package['model'].tree_.node_count} nodes to {HEADER_PATH}")
    print(f"Exported demo features for {len(demos)} classes to {DEMO_PATH}")


if __name__ == "__main__":
    main()
