import pandas as pd
from sentence_transformers import SentenceTransformer

# Same procedure as notebooks/build_factcheck_embeddings.ipynb: one record per claim,
# embedding the claim text only.
MODEL_NAME = "all-MiniLM-L6-v2"
TSV_FILES = ["data/train.tsv", "data/dev.tsv", "data/test.tsv"]
OUTPUT_PARQUET_PATH = "data/factcheck_vectors.parquet"


def load_claims() -> pd.DataFrame:
    """Merge the PUBHEALTH splits and drop records without a claim or explanation."""
    frames = []
    for path in TSV_FILES:
        frame = pd.read_csv(path, sep="\t")
        print(f"Loaded {path}: {len(frame)} rows")
        frames.append(frame)

    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["claim", "explanation"]).reset_index(drop=True)
    print(f"Valid records: {len(df)} | duplicate claims: {df['claim'].duplicated().sum()}")
    return df


def main():
    df = load_claims()

    print(f"Generating claim embeddings with {MODEL_NAME}...")
    model = SentenceTransformer(MODEL_NAME)
    embeddings = model.encode(
        df["claim"].astype(str).tolist(),
        batch_size=64,
        show_progress_bar=True,
        normalize_embeddings=True
    )
    df["embedding"] = embeddings.tolist()

    # Mixed-type text columns must be plain strings before Parquet serialization
    for col in df.columns:
        if col != "embedding" and df[col].dtype == "object":
            df[col] = df[col].astype(str)

    df.to_parquet(OUTPUT_PARQUET_PATH, index=False)
    print(f"Successfully generated {OUTPUT_PARQUET_PATH} with {len(df)} records.")


if __name__ == "__main__":
    main()
