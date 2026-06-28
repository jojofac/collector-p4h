import httpx

from eparse.config import Settings


class HttpClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        proxy = settings.proxy_url
        self._client = httpx.Client(
            headers={"User-Agent": settings.user_agent},
            proxy=proxy,
            timeout=30.0,
            follow_redirects=True,
        )

    def get(self, url: str) -> httpx.Response:
        return self._client.get(url)

    def get_json(self, url: str) -> dict:
        response = self.get(url)
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "HttpClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
