import os

from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer


load_dotenv()


MODEL_NAME = os.getenv(
    "MURSIT_MODEL",
    "newmindai/Mursit-Large-TR-Retrieval"
)

DEVICE = os.getenv(
    "MURSIT_DEVICE",
    "cuda"
)


class MursitEmbedding:

    def __init__(self):

        print(
            f"Loading embedding model: {MODEL_NAME}"
        )

        token = os.getenv("HF_TOKEN")

        if not token:
            # Eskiden os.environ["HF_TOKEN"] -> anlamsiz KeyError
            raise RuntimeError(
                "HF_TOKEN tanimli degil. .env dosyasina Hugging Face "
                "token'ini yaz (Mursit-Large gated model)."
            )

        self.model = SentenceTransformer(
            MODEL_NAME,
            token=token,
            device=DEVICE
        )

        print(
            "Mursit-Large loaded."
        )

        print(
            "Device:",
            self.model.device
        )

    def encode(
        self,
        texts,
        batch_size: int = 32
    ):

        return self.model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )

    def dimension(self):

        return (
            self.model
            .get_sentence_embedding_dimension()
        )


# ============================================================
# SINGLETON
# ============================================================

_embedding_instance = None

_mursit = None

def get_mursit():

    global _embedding_instance

    if _embedding_instance is None:

        _embedding_instance = MursitEmbedding()

    return _embedding_instance

