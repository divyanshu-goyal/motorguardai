#pragma once

#include <stdint.h>

constexpr uint16_t kMotorHealthWindowSize = 32;
constexpr int32_t kMotorHealthFeatureScale = 1000;
constexpr uint8_t kMotorHealthNodeCount = 17;

struct MotorHealthNode {
  int8_t feature;
  uint8_t left;
  uint8_t right;
  uint8_t prediction;
  int32_t thresholdMilli;
};

static const MotorHealthNode kMotorHealthNodes[] = {
    {1, 1, 16, 0, 11155586},
    {3, 2, 9, 0, 7852224},
    {5, 3, 6, 0, 18340183},
    {1, 4, 5, 0, 9315846},
    {-2, 255, 255, 0, 0},
    {-2, 255, 255, 0, 0},
    {4, 7, 8, 0, 4792323},
    {-2, 255, 255, 0, 0},
    {-2, 255, 255, 1, 0},
    {3, 10, 13, 0, 13469773},
    {2, 11, 12, 0, 1536483},
    {-2, 255, 255, 0, 0},
    {-2, 255, 255, 1, 0},
    {3, 14, 15, 0, 16952076},
    {-2, 255, 255, 0, 0},
    {-2, 255, 255, 1, 0},
    {-2, 255, 255, 1, 0},
};

static const char *const kMotorHealthLabels[] = {
    "healthy", "defective",
};

static inline uint64_t motorHealthIntegerSqrt(uint64_t value) {
  uint64_t result = 0;
  uint64_t bit = uint64_t(1) << 62;
  while (bit > value) {
    bit >>= 2;
  }
  while (bit != 0) {
    if (value >= result + bit) {
      value -= result + bit;
      result = (result >> 1) + bit;
    } else {
      result >>= 1;
    }
    bit >>= 2;
  }
  return result;
}

static inline bool motorHealthPredict(
    const int16_t window[kMotorHealthWindowSize][3],
    const char **label) {
  int64_t features[6];
  for (uint8_t axis = 0; axis < 3; ++axis) {
    int64_t total = 0;
    int64_t sumSquares = 0;
    int16_t minimum = window[0][axis];
    int16_t maximum = window[0][axis];
    for (uint16_t sample = 0; sample < kMotorHealthWindowSize;
         ++sample) {
      const int64_t value = window[sample][axis];
      total += value;
      sumSquares += value * value;
      if (window[sample][axis] < minimum) {
        minimum = window[sample][axis];
      }
      if (window[sample][axis] > maximum) {
        maximum = window[sample][axis];
      }
    }
    const int64_t varianceNumerator =
        kMotorHealthWindowSize * sumSquares - total * total;
    if (varianceNumerator < 0) {
      return false;
    }
    const uint64_t scaledVariance =
        static_cast<uint64_t>(varianceNumerator) *
        kMotorHealthFeatureScale * kMotorHealthFeatureScale;
    features[axis * 2] =
        motorHealthIntegerSqrt(scaledVariance) /
        kMotorHealthWindowSize;
    features[axis * 2 + 1] =
        static_cast<int64_t>(maximum - minimum) *
        kMotorHealthFeatureScale;
  }

  uint8_t nodeIndex = 0;
  for (uint8_t depth = 0; depth <= 4; ++depth) {
    if (nodeIndex >= kMotorHealthNodeCount) {
      return false;
    }
    const MotorHealthNode &node = kMotorHealthNodes[nodeIndex];
    if (node.feature < 0) {
      *label = kMotorHealthLabels[node.prediction];
      return true;
    }
    nodeIndex = features[node.feature] <= node.thresholdMilli
                    ? node.left
                    : node.right;
  }
  return false;
}
