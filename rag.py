import json
import numpy as np
import pandas as pd

from mock_llm import hash_embed, mock_answer


PROJECT = "/content/Airtel_Capstone"


def load_rag_store():
    chunks = pd.read_csv(
        f"{PROJECT}/outputs/article_chunks.csv"
    )

    embeddings = np.load(
        f"{PROJECT}/outputs/article_embeddings.npy"
    )

    with open(
        f"{PROJECT}/outputs/rag_choice.json",
        "r",
        encoding="utf-8"
    ) as f:
        choice = json.load(f)

    with open(
        f"{PROJECT}/outputs/system_prompt.txt",
        "r",
        encoding="utf-8"
    ) as f:
        system_prompt = f.read()

    return chunks, embeddings, choice, system_prompt


def answer_question(question, store):
    chunks, embeddings, choice, system_prompt = store

    question_embedding = np.asarray(
        hash_embed(question),
        dtype=float
    )

    similarities = embeddings @ question_embedding

    # Stable ordering: similarity descending,
    # lower chunk number first for ties.
    ranked_indices = sorted(
        range(len(similarities)),
        key=lambda i: (
            -float(similarities[i]),
            int(chunks.iloc[i]["chunk_number"])
        )
    )

    top_index = ranked_indices[0]
    top_similarity = float(similarities[top_index])

    threshold = float(choice["threshold"])
    k = int(choice["k"])

    if top_similarity < threshold:
        return "I don't have the information. Please contact support."

    selected_indices = ranked_indices[:k]

    facts = "\n".join(
        str(chunks.iloc[i]["chunk_text"])
        for i in selected_indices
    )

    prompt = (
        system_prompt
        + "\nFACTS:\n"
        + facts
        + "\nQUESTION: "
        + question
    )

    return mock_answer(prompt)
