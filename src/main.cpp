#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <cstring>
#include <math.h>

#include "motor_status_model.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#warning "Copy include/secrets.h.example to include/secrets.h to configure the API."
const char *WIFI_SSID = "";
const char *WIFI_PASSWORD = "";
const char *MOTORGUARD_API_URL = "";
const char *MOTORGUARD_API_TOKEN = "";
const char *MOTORGUARD_ROOT_CA = "";
#endif

constexpr uint32_t kSimulationPollIntervalMs = 2000;

WiFiClientSecure secureClient;
uint32_t lastSimulationPollMs = 0;
uint32_t lastAppliedRevision = 0;
bool hasAppliedRevision = false;
bool apiConfigured = false;

bool hasText(const char *value) {
  return value != nullptr && value[0] != '\0';
}

bool connectToWifi() {
  if (WiFi.status() == WL_CONNECTED) {
    return true;
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  const uint32_t startedAt = millis();
  while (WiFi.status() != WL_CONNECTED &&
         static_cast<uint32_t>(millis() - startedAt) < 15000) {
    delay(250);
  }

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("#ERROR,WiFi connection failed");
    return false;
  }
  Serial.printf("#WIFI,connected,%s\n", WiFi.localIP().toString().c_str());
  return true;
}

bool sendPrediction(const char *status, const double *features) {
  if (!connectToWifi()) {
    return false;
  }

  String payload;
  payload.reserve(400);
  payload = "{\"status\":\"";
  payload += status;
  payload += "\",\"demo\":true,\"features\":{";
  for (uint8_t index = 0; index < kMotorStatusFeatureCount; ++index) {
    if (index > 0) {
      payload += ",";
    }
    payload += "\"";
    payload += kMotorStatusFeatureNames[index];
    payload += "\":";
    payload += String(features[index], 6);
  }
  payload += "}}";

  HTTPClient http;
  if (!http.begin(secureClient, MOTORGUARD_API_URL)) {
    Serial.println("#ERROR,Could not initialize HTTPS request");
    return false;
  }
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", MOTORGUARD_API_TOKEN);
  const int responseCode = http.POST(payload);
  if (responseCode < 200 || responseCode >= 300) {
    Serial.printf("#ERROR,API response %d: %s\n", responseCode,
                  http.getString().c_str());
    http.end();
    return false;
  }
  Serial.printf("#API,%d\n", responseCode);
  http.end();
  return true;
}

String simulationUrl() {
  String url = MOTORGUARD_API_URL;
  const String readingsPath = "/api/readings";
  const int pathIndex = url.lastIndexOf(readingsPath);
  if (pathIndex < 0 ||
      pathIndex + readingsPath.length() != static_cast<int>(url.length())) {
    return "";
  }
  url.remove(pathIndex);
  url += "/api/simulation";
  return url;
}

void pollSimulation() {
  if (!connectToWifi()) {
    return;
  }

  const String url = simulationUrl();
  if (url.isEmpty()) {
    Serial.println("#ERROR,API URL must end in /api/readings");
    return;
  }

  HTTPClient http;
  if (!http.begin(secureClient, url)) {
    Serial.println("#ERROR,Could not initialize simulation request");
    return;
  }
  http.addHeader("X-API-Key", MOTORGUARD_API_TOKEN);
  const int responseCode = http.GET();
  if (responseCode < 200 || responseCode >= 300) {
    Serial.printf("#ERROR,Simulation API response %d: %s\n", responseCode,
                  http.getString().c_str());
    http.end();
    return;
  }

  JsonDocument document;
  const DeserializationError error = deserializeJson(document, http.getStream());
  http.end();
  if (error) {
    Serial.printf("#ERROR,Invalid simulation response: %s\n", error.c_str());
    return;
  }

  const uint32_t revision = document["revision"].as<uint32_t>();
  const char *category = document["category"] | "";
  if (category[0] == '\0') {
    Serial.println("#ERROR,Simulation response has no category");
    return;
  }
  if (hasAppliedRevision && revision == lastAppliedRevision) {
    return;
  }

  JsonObjectConst jsonFeatures = document["features"].as<JsonObjectConst>();
  double features[kMotorStatusFeatureCount];
  for (uint8_t index = 0; index < kMotorStatusFeatureCount; ++index) {
    JsonVariantConst value = jsonFeatures[kMotorStatusFeatureNames[index]];
    if (value.isNull()) {
      Serial.printf("#ERROR,Missing feature %s\n",
                    kMotorStatusFeatureNames[index]);
      return;
    }
    features[index] = value.as<double>();
    if (!isfinite(features[index])) {
      Serial.printf("#ERROR,Invalid feature %s\n",
                    kMotorStatusFeatureNames[index]);
      return;
    }
  }

  const char *predictedStatus = nullptr;
  if (!motorStatusPredict(features, &predictedStatus)) {
    Serial.println("#ERROR,Decision tree prediction failed");
    return;
  }
  if (strcmp(predictedStatus, category) != 0) {
    Serial.printf("#ERROR,Model prediction mismatch requested=%s actual=%s\n",
                  category, predictedStatus);
    return;
  }

  Serial.printf("#STATUS,%s\n", predictedStatus);
  if (sendPrediction(predictedStatus, features)) {
    lastAppliedRevision = revision;
    hasAppliedRevision = true;
  }
}

void setup() {
  Serial.begin(115200);
  apiConfigured =
      hasText(WIFI_SSID) && strcmp(WIFI_SSID, "your-wifi-network") != 0 &&
      hasText(WIFI_PASSWORD) && hasText(MOTORGUARD_API_URL) &&
      strstr(MOTORGUARD_API_URL, "your-host.example") == nullptr &&
      hasText(MOTORGUARD_API_TOKEN) &&
      strcmp(MOTORGUARD_API_TOKEN, "set-the-same-token-on-the-server") != 0 &&
      hasText(MOTORGUARD_ROOT_CA);

  if (apiConfigured) {
    secureClient.setCACert(MOTORGUARD_ROOT_CA);
    connectToWifi();
  } else {
    Serial.println("#ERROR,Configure WiFi API token URL and root CA in secrets.h");
  }
  Serial.println("#BOOT,FOUR_CLASS_DEMO_READY");
}

void loop() {
  if (!apiConfigured ||
      static_cast<uint32_t>(millis() - lastSimulationPollMs) <
          kSimulationPollIntervalMs) {
    return;
  }
  lastSimulationPollMs = millis();
  pollSimulation();
}
