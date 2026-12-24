"""build/blocktroll_npu.onnx 를 DEEPX DX-COM 으로 .dxnn 컴파일한다 (x86_64 리눅스 전용)."""
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

BUILD = Path(__file__).resolve().parent / "build"


class Calibration(Dataset):
    def __init__(self):
        data = np.load(BUILD / "calibration.npz")
        self.embeds = torch.from_numpy(data["embeds"]).float()
        self.mask = torch.from_numpy(data["mask"]).float()

    def __len__(self):
        return len(self.embeds)

    def __getitem__(self, index):
        # key 는 ONNX 입력 이름과 같아야 한다. batch 차원은 DataLoader 가 붙인다.
        return {"embeds": self.embeds[index], "mask": self.mask[index]}


def main():
    import dx_com

    dataset = Calibration()
    dx_com.compile(
        model=str(BUILD / "blocktroll_npu.onnx"),
        output_dir=str(BUILD / "dxnn"),
        dataloader=DataLoader(dataset, batch_size=1),
        calibration_num=len(dataset),
        use_gpu=False,
        gen_log=True,  # CPU 로 빠진 연산자를 compiler.log 에서 확인
    )
    print(f"[OK] {BUILD / 'dxnn'}")


if __name__ == "__main__":
    main()
