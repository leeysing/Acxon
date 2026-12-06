"""VoxCPM2 in its own process, so closing it returns all GPU memory.

Reads one JSON request per line on stdin, answers on stdout with lines starting "@@".
Network access is refused: this process must work offline.
"""
import json
import os
import socket
import subprocess
import sys

protocol = sys.stdout
sys.stdout = sys.stderr  # libraries print freely without breaking the protocol

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
_LOCAL = {"127.0.0.1", "::1", "localhost", None}
_connect_real, _lookup_real = socket.socket.connect, socket.getaddrinfo


def _connect(self, address):
    if isinstance(address, tuple) and address[0] not in _LOCAL:
        raise OSError("network disabled in voice process")
    return _connect_real(self, address)


def _lookup(host, *args, **kwargs):
    if host not in _LOCAL:
        raise OSError("network disabled in voice process")
    return _lookup_real(host, *args, **kwargs)


socket.socket.connect = _connect
socket.getaddrinfo = _lookup


def send(message: dict) -> None:
    protocol.write("@@" + json.dumps(message) + "\n")
    protocol.flush()


def cap_gpu_memory(torch) -> None:
    # torch.cuda.mem_get_info() ignores other processes on Windows; nvidia-smi does not.
    query = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ).stdout.splitlines()[0]
    free, total = (int(value) for value in query.split(","))
    torch.cuda.set_per_process_memory_fraction(max(free - 500, 0) / total)


def main() -> None:
    model_dir = sys.argv[1]
    try:
        import numpy as np
        import soundfile as sf
        import torch
        from voxcpm import VoxCPM

        cap_gpu_memory(torch)
        model = VoxCPM.from_pretrained(model_dir, load_denoiser=False, optimize=False)
        rate = model.tts_model.sample_rate
    except Exception as error:  # reported to the app, which shows it to the user
        send({"ready": False, "error": f"{type(error).__name__}: {error}"[:500]})
        return
    send({"ready": True, "sample_rate": rate})

    for line in sys.stdin:
        request = json.loads(line)
        try:
            gap = np.zeros(int(rate * 0.35), dtype=np.float32)
            pieces = []
            for index, chunk in enumerate(request["chunks"]):
                torch.manual_seed(request["seed"] + index)
                instruction = request["instruction"]
                text = f"({instruction}){chunk}" if instruction else chunk
                audio = model.generate(
                    text=text, reference_wav_path=request["reference"],
                    cfg_value=2.0, inference_timesteps=request["steps"],
                )
                pieces += [np.asarray(audio, dtype=np.float32), gap]
            audio = np.concatenate(pieces[:-1])
            sf.write(request["out"], audio, rate, subtype="PCM_24")
            send({"ok": True, "seconds": round(len(audio) / rate, 2)})
        except torch.cuda.OutOfMemoryError:
            send({"ok": False, "error": "显存不足。请关闭 Blender 等占显存的程序后重试。", "fatal": True})
            return
        except Exception as error:
            send({"ok": False, "error": f"{type(error).__name__}: {error}"[:500]})


if __name__ == "__main__":
    main()
