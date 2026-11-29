from app.log import logger


def load(rows):
    logger.info("loaded %d rows", len(rows))
    return [r for r in rows if r.get("id")]
