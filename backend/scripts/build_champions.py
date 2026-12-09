r"""Build app/data/champions.json: every season's drivers' and constructors' champion.

Run it once (and again only if you want to: newer seasons are also found at runtime):

    .venv\Scripts\python.exe -m scripts.build_champions

It makes about 140 requests to Jolpica, spaced out to stay under its rate limit,
so it takes a minute or two. Seasons that haven't finished are left out.
"""

import asyncio
import json
from datetime import UTC, datetime

import truststore

truststore.inject_into_ssl()

from fastapi import HTTPException  # noqa: E402

from app import champions  # noqa: E402


async def with_retries(make, attempts: int = 4):
    """Jolpica sometimes answers 502 for a while: wait and try again."""
    for attempt in range(attempts):
        try:
            return await make()
        except HTTPException:
            if attempt == attempts - 1:
                raise
            await asyncio.sleep(5 * (attempt + 1))


async def build() -> dict:
    data = {kind: {} for kind in champions.KINDS}
    this_year = datetime.now(UTC).year
    for year in range(champions.FIRST_SEASON["drivers"], this_year + 1):
        # Only this year's season can still be running (a season never runs into the next year)
        if year == this_year and not await with_retries(lambda year=year: champions.season_over(year)):
            print(f"{year}: not finished, stopping")
            break
        for kind in champions.KINDS:
            if year >= champions.FIRST_SEASON[kind]:
                winner = await with_retries(lambda kind=kind, year=year: champions.champion(kind, year))
                if winner:
                    data[kind][str(year)] = winner
        print(year, data["drivers"].get(str(year)), data["constructors"].get(str(year), "-"))
    return data


if __name__ == "__main__":
    result = asyncio.run(build())
    champions.DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    champions.DATA_FILE.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"Saved {len(result['drivers'])} drivers' and {len(result['constructors'])} constructors' champions")
