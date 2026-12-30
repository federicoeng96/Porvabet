from app.engine.decision.market_check import OutcomeCheck
from app.models.prediction import Prediction
from app.schemas.analysis import MarketViewOut, SiteCheckOut


def market_view(prediction: Prediction, check: OutcomeCheck) -> MarketViewOut:
    average_odds = prediction.market_probability
    return MarketViewOut(
        checks=[
            SiteCheckOut(bookmaker_id=site, probability=c.probability, others=c.others)
            for site, c in check.by_site.items()
        ],
        probability=check.market(average_odds),
        model_is_far=check.is_far(prediction.model_probability, average_odds),
    )
