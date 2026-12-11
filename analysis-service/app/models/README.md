# Third-Party Models

This folder holds the only trained models the service uses. Record every model here so that
legal and security reviewers can audit it.

## Face detection

| Item | Value |
|---|---|
| File | `face_detection_yunet_2023mar.onnx` |
| Purpose | Locates a face and five landmarks (eyes, nose tip, mouth corners) for the skin parameter scores |
| Source | OpenCV Model Zoo: https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet |
| Licence | MIT (copy in `face_detection_yunet.LICENSE`); commercial use is permitted. Legal must confirm. |
| Size | 232,589 bytes |
| SHA-256 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| Retrieved | 2026-12-09 |

## Face landmarks

| Item | Value |
|---|---|
| File | `face_landmark.tflite` |
| Purpose | Places 468 landmarks on a detected face, from which the face regions (forehead, cheeks, and so on) are derived |
| Source | Google MediaPipe: https://storage.googleapis.com/mediapipe-assets/face_landmark.tflite (project: https://github.com/google-ai-edge/mediapipe) |
| Licence | Apache 2.0 (copy in `face_landmark.LICENSE`); commercial use is permitted. Legal must confirm. |
| Size | 1,242,398 bytes |
| SHA-256 | `1055cb9d4a9ca8b8c688902a3a5194311138ba256bcc94e336d8373a5f30c814` |
| Retrieved | 2026-12-09 |
| Runtime | OpenCV (`cv2.dnn.readNetFromTFLite`); no additional package |

## Rules

- The service checks the SHA-256 digest of each file at start-up and refuses to start when a file
  differs (see `app/analysis/face_detector.py` and `app/analysis/face_landmarks.py`).
- To upgrade a model: review the new file and its licence, replace the file, update the digest
  in the code and in this table, and run the test suite.
- The models locate a face and its parts only. They do not identify people.
- Face landmarks describe the geometry of a face. The service uses them for the current request
  only; it does not return, store, or log them. Privacy review must confirm that this use is
  covered by the consent the application collects.
- The accuracy of the models on the company's own users has not been measured.
