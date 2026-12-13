"""Human review history and selection of current knowledge for investigations."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from case_database import Article, Base, now


class KnowledgeReview(Base):
    __tablename__ = "knowledge_reviews"
    id = Column(Integer, primary_key=True)
    article_id = Column(ForeignKey("knowledge_articles.id"), nullable=False, index=True)
    status = Column(String, nullable=False)
    reason = Column(Text, nullable=False)
    reviewer = Column(String, nullable=False)
    created = Column(DateTime(timezone=True), default=now)


def article_library(db):
    latest = {}
    for review in db.query(KnowledgeReview).order_by(KnowledgeReview.id.desc()):
        latest.setdefault(review.article_id, review)
    entries = []
    for article in db.query(Article).order_by(Article.title):
        review = latest.get(article.id)
        entries.append(
            dict(
                id=article.id,
                title=article.title,
                body=article.body,
                status=review.status if review else "Current",
                reason=review.reason if review else "",
                reviewer=review.reviewer if review else "",
                review_id=review.id if review else 0,
            )
        )
    return entries
