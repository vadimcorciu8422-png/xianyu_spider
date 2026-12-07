
import traceback

from fastapi import APIRouter, HTTPException, Query

from xianyu.mtop import LOGIN_EXPIRED_HINT, probe_login
from xianyu.schemas import SearchBody
from xianyu.search import save_to_db, scrape_xianyu_http

router = APIRouter()


async def _run_search(body: SearchBody, include_items=False):
    snapshot = await probe_login()
    filters = body.filters()
    data_list = await scrape_xianyu_http(
        body.keyword, body.max_pages, filters=filters
    )
    new_count, new_ids = (0, [])
    if data_list:
        new_count, new_ids = await save_to_db(data_list)

    payload = {
        "status": "success",
        "keyword": body.keyword,
        "logged_in": bool(snapshot.get("logged_in")),
        "user_id": snapshot.get("user_id") or "",
        "filters": filters.public_dict(),
        "total_results": len(data_list),
        "new_records": new_count,
        "new_record_ids": new_ids,
    }

    if include_items:
        payload["items"] = data_list

    if snapshot.get("login_expired"):
        payload["login_expired"] = True
        payload["hint"] = snapshot.get("hint") or LOGIN_EXPIRED_HINT

    return payload


@router.post("/search/")
async def search_items(body: SearchBody):
    try:
        return await _run_search(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"爬取失败: {exc}") from exc


@router.get("/search")
async def search_items_get(
    keyword: str = Query(..., min_length=1, max_length=100),
    max_pages: int = Query(1, ge=1, le=3),
    sort: str = Query("newest"),
    min_price: int | None = Query(None, ge=0),
    max_price: int | None = Query(None, ge=0),
    province: str | None = Query(None),
    city: str | None = Query(None),
    publish_days: int | None = Query(None, ge=1, le=180),
):
    try:
        body = SearchBody(
            keyword=keyword,
            max_pages=max_pages,
            sort=sort,
            min_price=min_price,
            max_price=max_price,
            province=province,
            city=city,
            publish_days=publish_days,
        )
        return await _run_search(body, include_items=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"爬取失败: {exc}") from exc
        
