"""KoELECTRA 분류기를 DEEPX NPU용 ONNX로 내보내고, 원본과 출력을 비교한다.

원본 그래프에서 바꾼 것:
  1. 단어/위치 임베딩 조회는 CPU(호스트)에 남긴다 → NPU 입력은 float32 임베딩
  2. 어텐션 마스크는 [1, heads, L, L] 로 미리 펼쳐 입력으로 받는다
  3. GELU 는 Erf 조합이 아니라 ONNX Gelu 연산자 하나로 내보낸다 (opset 20)
"""
import json
import os
import random
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "npu" / "build"
MODEL_DIR = Path(os.environ.get("MODEL_DIR", ROOT / "models" / "blocktroll-koelectra"))
BASE_MODEL = "monologg/koelectra-small-v3-discriminator"
DATASET = ROOT / "datasets" / "handmade" / "Blocktroll_dataset.json"
MAX_LEN = 128
CALIBRATION_NUM = 100


def load():
    trained = (MODEL_DIR / "config.json").exists() and any(
        (MODEL_DIR / f).exists() for f in ("model.safetensors", "pytorch_model.bin")
    )
    source = str(MODEL_DIR) if trained else BASE_MODEL
    if not trained:
        print(f"[WARN] {MODEL_DIR} 에 학습된 가중치가 없어 {BASE_MODEL} 를 씁니다.")
        print("[WARN] 분류 헤드가 무작위라 컴파일 가능 여부만 볼 수 있습니다 (정확도 의미 없음).")
    torch.manual_seed(0)
    model = AutoModelForSequenceClassification.from_pretrained(
        source, attn_implementation="eager", **({} if trained else {"num_labels": 3})
    ).eval()
    return model, AutoTokenizer.from_pretrained(source)


class NpuGraph(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, embeds, mask):
        electra = self.model.electra
        hidden = embeds
        if hasattr(electra, "embeddings_project"):
            hidden = electra.embeddings_project(hidden)
        hidden = electra.encoder(hidden, attention_mask=mask).last_hidden_state
        return self.model.classifier(hidden)


def prepare(model, tokenizer, text):
    """호스트 CPU 에서 하는 전처리. 추론 때도 똑같이 해야 한다."""
    enc = tokenizer(text, padding="max_length", truncation=True,
                    max_length=MAX_LEN, return_tensors="pt")
    with torch.no_grad():
        embeds = model.electra.embeddings(
            input_ids=enc["input_ids"], token_type_ids=enc["token_type_ids"]
        )
    mask = (1.0 - enc["attention_mask"][:, None, None, :].float()) * -10000.0
    heads = model.config.num_attention_heads
    return enc, embeds, mask.expand(1, heads, MAX_LEN, MAX_LEN).contiguous()


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    model, tokenizer = load()
    graph = NpuGraph(model).eval()  # eval() 이 없으면 export 뒤에 dropout 이 켜진다

    texts = [row["text"] for row in json.loads(DATASET.read_text(encoding="utf-8"))]
    random.Random(0).shuffle(texts)

    torch.onnx.register_custom_op_symbolic(
        "aten::gelu", lambda g, x, approximate="none": g.op("Gelu", x), 20
    )
    _, embeds, mask = prepare(model, tokenizer, texts[0])
    path = BUILD / "blocktroll_npu.onnx"
    torch.onnx.export(graph, (embeds, mask), str(path), input_names=["embeds", "mask"],
                      output_names=["logits"], opset_version=20, dynamo=False)

    exported = onnx.load(str(path))
    onnx.checker.check_model(exported)
    print("[OPS]", dict(Counter(node.op_type for node in exported.graph.node)))

    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    worst = 0.0
    for text in texts[:20]:
        enc, embeds, mask = prepare(model, tokenizer, text)
        with torch.no_grad():
            reference = model(**enc).logits.numpy()
        output = session.run(None, {"embeds": embeds.numpy(), "mask": mask.numpy()})[0]
        worst = max(worst, float(np.abs(reference - output).max()))
    print(f"[CHECK] 원본 PyTorch 대비 logits 최대 차이 (20문장): {worst:.2e}")
    if worst > 1e-4:
        raise SystemExit("[FAIL] 내보낸 그래프의 출력이 원본과 다릅니다.")

    samples = [prepare(model, tokenizer, t) for t in texts[:CALIBRATION_NUM]]
    np.savez(BUILD / "calibration.npz",
             embeds=np.concatenate([s[1].numpy() for s in samples]),
             mask=np.concatenate([s[2].numpy() for s in samples]))
    print(f"[OK] {path}")


if __name__ == "__main__":
    main()
