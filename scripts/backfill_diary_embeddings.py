"""검색용 벡터(diary_embedding)가 없는 완료 일기에 벡터를 채워 넣는다. (챗봇 일기 검색용)

- 일기 저장 시 벡터를 만드는 기능(형승, 12/08)이 생기기 전에 쓴 일기, 또는 그때 벡터 생성이 실패한 일기가 대상
- 벡터 내용은 일기 저장 때와 같다: AI 요약(ai_summaries) + AI 코멘트(ai_review)  → embedding_service.save_diary_embedding
- AI 분석 결과가 없는 일기는 만들 재료가 없어 건너뛰고 개수만 알려 준다
- 일기 본문·요약은 출력하지 않는다 (diary_id와 개수만)

실행 (루트에서):
  python scripts/backfill_diary_embeddings.py           # 미리보기: 대상 개수만 출력, 아무것도 바꾸지 않음
  python scripts/backfill_diary_embeddings.py --apply   # 실제로 벡터 생성·저장 (OpenAI 임베딩 호출, 일기 1개당 1회)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from backend.app.core.database import SessionLocal, engine  # noqa: E402

TARGETS = text(
    """
    SELECT d.diary_id,
           a.analyzed_data ->> 'ai_summaries' AS ai_summaries,
           a.analyzed_data ->> 'ai_review'    AS ai_review
    FROM public.diaries AS d
    LEFT JOIN public.diary_embedding AS de ON de.diary_id = d.diary_id
    LEFT JOIN public.diaries_ai_analysis AS a ON a.diary_id = d.diary_id
    WHERE d.status = 'completed' AND de.diary_id IS NULL
    ORDER BY d.date
    """
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="실제로 벡터를 만들어 저장한다")
    args = parser.parse_args()

    if engine is None:
        print("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")
        return

    db = SessionLocal()
    try:
        rows = db.execute(TARGETS).mappings().all()
        ready = [r for r in rows if (r["ai_summaries"] or "").strip() or (r["ai_review"] or "").strip()]
        no_analysis = len(rows) - len(ready)
        print(f"벡터가 없는 완료 일기: {len(rows)}개")
        print(f"  - 만들 수 있음 (AI 분석 있음): {len(ready)}개")
        print(f"  - 건너뜀 (AI 분석 없음): {no_analysis}개")

        if not args.apply:
            print("\n미리보기만 했어요. 실제로 저장하려면 --apply 를 붙여 다시 실행하세요.")
            return

        # OpenAI 클라이언트는 실제로 만들 때만 불러온다
        from backend.app.services.embedding_service import save_diary_embedding

        done = failed = 0
        for row in ready:
            try:
                save_diary_embedding(db, row["diary_id"], row["ai_summaries"] or "", row["ai_review"] or "")
                db.commit()
                done += 1
                print(f"  저장: {row['diary_id']}")
            except Exception as error:  # 하나가 실패해도 나머지는 계속
                db.rollback()
                failed += 1
                print(f"  실패: {row['diary_id']} ({type(error).__name__})")
        print(f"\n완료: {done}개 저장, {failed}개 실패")
    finally:
        db.close()


if __name__ == "__main__":
    main()
