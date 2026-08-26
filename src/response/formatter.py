def success_response(answer: str, source_url: str, source_title: str, last_updated: str, scheme: str, amc: str) -> dict:
    return {
        "status": "success",
        "answer": answer,
        "source": {"url": source_url, "title": source_title},
        "last_updated": last_updated,
        "scheme": scheme,
        "amc": amc
    }

def rejection_response(reason: str, message: str) -> dict:
    return {
        "status": "rejected",
        "reason": reason,
        "message": message
    }

def fallback_response() -> dict:
    return {
        "status": "fallback",
        "message": "Could not verify the requested information from the approved official sources."
    }
