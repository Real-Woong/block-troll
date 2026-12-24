# BlockTroll → DEEPX DX-M1 NPU

KoELECTRA 3분류기(TOXIC / SPAM / TAUNT)를 DEEPX NPU용으로 컴파일해 보는 실험.

## 실행 (Windows WSL2 Ubuntu)

```bash
bash npu/run_wsl.sh
```

학습한 가중치가 `models/blocktroll-koelectra/`(또는 `MODEL_DIR`)에 있으면 그것을 쓰고,
없으면 base 모델 + 무작위 분류 헤드를 씁니다(컴파일 확인용).

결과는 `npu/build/`(Git 제외): `blocktroll_npu.onnx`, `calibration.npz`,
`dxnn/*.dxnn`, `dxnn/compiler.log`, `compile_output.txt`.

## 상태 (2026-12-24)

| 항목 | 상태 |
|---|---|
| ONNX 내보내기, 원본과 출력 일치 | macOS에서 확인 |
| 연산자가 DX-COM v2.5.1 지원 표에 있음 | 문서 대조로 확인 |
| `.dxnn` 컴파일 | **미확인** |
| WSL2에서 DX-COM 동작 | **미확인** (공식 지원 목록에 명시 없음) |
| NPU에서의 속도, INT8 정확도 | **미확인** (하드웨어 필요) |

## 추론 때 호스트가 할 일

`export_onnx.py`의 `prepare()`와 같아야 합니다: 토큰화 → 임베딩 조회 → 어텐션 마스크 생성.
NPU 출력은 logits이고 sigmoid는 호스트에서 적용합니다.

## 근거 문서

- https://developer.deepx.ai/tech-docs/DXNN-SDK/DX-COM/Building_Models/
- https://developer.deepx.ai/tech-docs/DXNN-SDK/DX-COM/02_06_Execution_of_DX-COM/
