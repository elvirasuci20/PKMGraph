from hashlib import sha256
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).parent / "live/encoder"


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model = b"".join(p.read_bytes() for p in sorted(SOURCE.glob("model.*")))
        tok = (SOURCE / "tokenizer.json").read_bytes()
        if (
            sha256(model).hexdigest() != "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f"
            or sha256(tok).hexdigest() != "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"
        ):
            raise ValueError("Missing or incomplete MiniLM files. Extract the complete dashboard package.")
        self.tokenizer = Tokenizer.from_str(tok.decode())
        self.tokenizer.enable_truncation(max_length=128)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        self.session = ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])

    def __call__(self, text):
        enc = self.tokenizer.encode(text.strip())
        data = dict(input_ids=enc.ids, attention_mask=enc.attention_mask, token_type_ids=enc.type_ids)
        inputs = {v.name: np.array([data[v.name]], dtype=np.int64) for v in self.session.get_inputs()}
        vec = self.session.run(None, inputs)[0][0].mean(0)
        return vec / max(1e-8, np.linalg.norm(vec))
