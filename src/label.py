"""Разметка: языковая модель отмечает, на что жалуется автор отзыва. Готовый результат уже лежит в data/labels.jsonl.

Нужны переменные окружения OPENAI_BASE_URL, OPENAI_API_KEY и LLM (имя модели).
"""

import json
import os
import sys

from openai import OpenAI

from common import ASPECTS, connect

PROMPT = """You annotate Amazon customer reviews of video games and gaming hardware.
For each review list the aspects the reviewer explicitly complains about:
{aspects}
Answer with a JSON array only: [{{"id": "<id>", "complaints": ["<aspect>", ...]}}, ...]"""
PER_RATING = [4000, 3000, 3000, 4000, 6000]  # сколько отзывов с оценкой 1, 2, 3, 4 и 5: низких берём с запасом


def main(path="data/labels.jsonl", scale=1.0):
    system = PROMPT.format(aspects="\n".join(f'- "{key}": {a["en"]}' for key, a in ASPECTS.items()))
    rows = connect().execute("""
        select id, text[:1500] from source where day < '2022-01-01'
        qualify row_number() over (partition by rating order by id) <= ?[rating] * ?""", [PER_RATING, scale]).fetchall()
    llm = OpenAI()
    with open(path, "w") as out:
        for i in range(0, len(rows), 10):
            reviews = "\n\n".join(f"[id: {id}]\n{text}" for id, text in rows[i:i + 10])
            answer = llm.chat.completions.create(model=os.environ["LLM"], messages=[
                {"role": "system", "content": system}, {"role": "user", "content": reviews}]).choices[0].message.content
            for row in json.loads(answer[answer.index("["):answer.rindex("]") + 1]):
                out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:2], *map(float, sys.argv[2:3]))
