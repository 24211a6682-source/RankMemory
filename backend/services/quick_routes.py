"""Authenticated ephemeral homepage scans; no database or memory writes."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from services.identity import same_site_host, url_domain
from services.intelligence import Failure, HttpProducer, configured
from state.auth import authenticated_user

router = APIRouter(prefix="/api/v1/quick", dependencies=[Depends(authenticated_user)])


class QuickInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    url: str = Field(max_length=300)


async def run(body, pack):
    try:
        domain = url_domain(body.url)
        if body.url not in ("https://" + domain, "https://" + domain + "/"):
            raise ValueError()
    except ValueError:
        raise Failure(422, "https_origin_required") from None
    client = configured()
    if not isinstance(client, HttpProducer):
        raise Failure(503, "real_crawler_required")
    path = "/api/v1/quick/" + ("fix-pack" if pack else "scan")
    result = await client.request(path, {"target_url": "https://" + domain}, 30)
    try:
        if (not same_site_host(url_domain(result["url"]), domain)
                or result["origin"] != "live" or result["fetch_engine"] != "aiohttp+bs4"
                or result["simulation"] is not pack or bool(result.get("zip_base64")) != pack):
            raise ValueError()
    except (KeyError, ValueError, TypeError):
        raise Failure() from None
    return result


@router.post("/scan")
async def scan(body: QuickInput):
    return await run(body, False)


@router.post("/fix-pack")
async def fix_pack(body: QuickInput):
    return await run(body, True)
