#pragma once

#include <stdint.h>

constexpr uint8_t kMotorStatusFeatureCount = 7;
constexpr uint8_t kMotorStatusClassCount = 4;
constexpr uint8_t kMotorStatusDemoCount = 4;
constexpr uint16_t kMotorStatusNodeCount = 71;

struct MotorStatusTreeNode {
  int8_t feature;
  uint16_t left;
  uint16_t right;
  uint8_t prediction;
  double threshold;
};

static const char *const kMotorStatusLabels[] = {
    "NORMAL",
    "OVERCURRENT",
    "OVERHEAT",
    "UNBALANCE",
};

static const char *const kMotorStatusFeatureNames[] = {
    "vib_rms",
    "vib_mean",
    "vib_std",
    "current_rms",
    "current_mean",
    "current_std",
    "temp_C",
};

static const MotorStatusTreeNode kMotorStatusNodes[] = {
    {6, 1, 68, 0, 59.8700008392334},
    {2, 2, 45, 0, 0.29500000178813934},
    {3, 3, 6, 0, 0.23499999940395355},
    {4, 4, 5, 0, 0.17500000447034836},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 0, 0.0},
    {3, 7, 26, 0, 0.24499999731779099},
    {5, 8, 21, 0, 0.13499999791383743},
    {6, 9, 14, 0, 40.375},
    {2, 10, 11, 0, 0.14500000327825546},
    {-1, 0, 0, 1, 0.0},
    {5, 12, 13, 0, 0.11499999836087227},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 0, 0.0},
    {2, 15, 18, 0, 0.20499999821186066},
    {1, 16, 17, 0, 8.805000305175781},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 1, 0.0},
    {4, 19, 20, 0, 0.20499999821186066},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 1, 0.0},
    {6, 22, 25, 0, 37.65500068664551},
    {5, 23, 24, 0, 0.14500000327825546},
    {-1, 0, 0, 1, 0.0},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 1, 0.0},
    {5, 27, 38, 0, 0.13499999791383743},
    {4, 28, 33, 0, 0.2149999961256981},
    {6, 29, 30, 0, 38.375},
    {-1, 0, 0, 0, 0.0},
    {0, 31, 32, 0, 8.769999980926514},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 1, 0.0},
    {2, 34, 37, 0, 0.26999999582767487},
    {2, 35, 36, 0, 0.24499999731779099},
    {-1, 0, 0, 1, 0.0},
    {-1, 0, 0, 1, 0.0},
    {-1, 0, 0, 0, 0.0},
    {6, 39, 44, 0, 36.96999931335449},
    {2, 40, 41, 0, 0.19500000029802322},
    {-1, 0, 0, 0, 0.0},
    {2, 42, 43, 0, 0.22500000149011612},
    {-1, 0, 0, 1, 0.0},
    {-1, 0, 0, 1, 0.0},
    {-1, 0, 0, 1, 0.0},
    {6, 46, 47, 0, 38.21999931335449},
    {-1, 0, 0, 0, 0.0},
    {6, 48, 59, 0, 41.53000068664551},
    {6, 49, 56, 0, 40.90999984741211},
    {4, 50, 51, 0, 0.1850000023841858},
    {-1, 0, 0, 0, 0.0},
    {2, 52, 53, 0, 0.3050000071525574},
    {-1, 0, 0, 0, 0.0},
    {1, 54, 55, 0, 9.045000076293945},
    {-1, 0, 0, 3, 0.0},
    {-1, 0, 0, 3, 0.0},
    {1, 57, 58, 0, 8.84499979019165},
    {-1, 0, 0, 0, 0.0},
    {-1, 0, 0, 0, 0.0},
    {6, 60, 67, 0, 47.53499984741211},
    {3, 61, 66, 0, 0.23499999940395355},
    {6, 62, 63, 0, 42.06500053405762},
    {-1, 0, 0, 0, 0.0},
    {6, 64, 65, 0, 42.5},
    {-1, 0, 0, 3, 0.0},
    {-1, 0, 0, 3, 0.0},
    {-1, 0, 0, 3, 0.0},
    {-1, 0, 0, 0, 0.0},
    {6, 69, 70, 0, 60.010000228881836},
    {-1, 0, 0, 2, 0.0},
    {-1, 0, 0, 2, 0.0},
};

static const double kMotorStatusDemoFeatures[][kMotorStatusFeatureCount] = {
    {9.06, 9.06, 0.14, 0.22, 0.19, 0.11, 30.94},
    {8.91, 8.9, 0.22, 0.27, 0.23, 0.15, 36.94},
    {9.08, 9.08, 0.24, 0.23, 0.2, 0.12, 60.02},
    {8.84, 8.83, 0.33, 0.24, 0.19, 0.13, 38.75},
};

static const char *const kMotorStatusDemoExpected[] = {
    "NORMAL",
    "OVERCURRENT",
    "OVERHEAT",
    "UNBALANCE",
};

static inline bool motorStatusPredict(
    const double features[kMotorStatusFeatureCount],
    const char **label) {
  uint16_t nodeIndex = 0;
  for (uint16_t visited = 0; visited < kMotorStatusNodeCount; ++visited) {
    if (nodeIndex >= kMotorStatusNodeCount) {
      return false;
    }
    const MotorStatusTreeNode &node = kMotorStatusNodes[nodeIndex];
    if (node.feature < 0) {
      *label = kMotorStatusLabels[node.prediction];
      return true;
    }
    nodeIndex = features[node.feature] <= node.threshold
                    ? node.left
                    : node.right;
  }
  return false;
}
