import json
from collections.abc import Callable
from urllib.request import Request, urlopen


class SleeperClient:
    def __init__(self, league_id: str, get_json: Callable[[str], object] | None = None):
        self.league_id = league_id
        self._get_json = get_json or self._request_json

    def drafts(self) -> list[dict]:
        return self._get_json(f"https://api.sleeper.app/v1/league/{self.league_id}/drafts")

    def draft(self, draft_id: str) -> dict:
        return self._get_json(f"https://api.sleeper.app/v1/draft/{draft_id}")

    def picks(self, draft_id: str) -> list[dict]:
        return self._get_json(f"https://api.sleeper.app/v1/draft/{draft_id}/picks")

    def players(self) -> dict[str, dict]:
        return self._get_json("https://api.sleeper.app/v1/players/nfl")

    @staticmethod
    def _request_json(url: str) -> object:
        request = Request(url, headers={"User-Agent": "sleeper-draft-agent/0.1"})
        with urlopen(request, timeout=5) as response:
            return json.load(response)
