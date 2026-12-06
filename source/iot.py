from urllib.parse import unquote, urlsplit

import requests
import config

connected_to_iot = False
id2 = 0
data3 = {}


def connect(key: str | int, timeout: tuple[float, float] = (5.0, 60.0)) -> dict:
    global connected_to_iot, id2, data3

    url = f"{config.IOT_API.rstrip('/')}/connect"
    payload = {"scriptb": True, "connect_key": key}

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        connected_to_iot = False
        raise RuntimeError(f"Failed to connect to IoT API at {url}") from exc

    parsed = response.json() if response.content else {}
    if not isinstance(parsed, dict):
        connected_to_iot = False
        raise ValueError("Expected JSON object from connect endpoint")

    data3 = parsed
    id2 = data3.get("id", 0)
    connected_to_iot = True
    return data3


def senddata(data, timeout: tuple[float, float] = (5.0, 30.0)) -> dict | str:
    if not connected_to_iot:
        return "IOTNOTCONNECTED"

    url = config.IOT_API.rstrip("/")
    payload = {"id3": id2, "data2": data}

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to send data to IoT API at {url}") from exc

    return response.json() if response.content else {"status": response.status_code}

def getdata(name):
    if not connected_to_iot:
        return "IOTNOTCONNECTED"

    url = config.IOT_API.rstrip("/")
    
    try:
        response = requests.post(url, {"id": id2, "name": name})
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to send data to IoT API at {url}") from exc
    
    return response.json() if response.content else {"status": response.status_code}


def fetch(method: str, endpoint: str, payload=None, timeout: tuple[float, float] = (5.0, 30.0)):
    """Make a GET or POST request to a relative path on the configured IoT API."""
    base_url = config.IOT_API.rstrip("/")
    if not base_url:
        raise ValueError("Configure IOT_API before using fetchiot.")

    parsed_endpoint = urlsplit(endpoint)
    if parsed_endpoint.scheme or parsed_endpoint.netloc or parsed_endpoint.fragment:
        raise ValueError("IoT fetch only accepts a relative API path.")
    decoded_path = unquote(parsed_endpoint.path)
    if "\\" in decoded_path or any(part == ".." for part in decoded_path.split("/")):
        raise ValueError("IoT fetch path contains an invalid traversal segment.")
    if method not in ("get", "post"):
        raise ValueError("IoT fetch supports only GET and POST.")

    url = f"{base_url}/{parsed_endpoint.path.lstrip('/')}"
    if parsed_endpoint.query:
        url = f"{url}?{parsed_endpoint.query}"

    try:
        if method == "get":
            response = requests.get(
                url,
                params={"id": id2} if connected_to_iot else None,
                timeout=timeout,
            )
        else:
            request_payload = payload if payload is not None else {}
            if connected_to_iot and isinstance(request_payload, dict):
                request_payload.setdefault("id", id2)
            response = requests.post(url, json=request_payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"IoT {method.upper()} request failed for {url}") from exc

    if not response.content:
        return {"status": response.status_code}

    try:
        return response.json()
    except ValueError:
        return response.text