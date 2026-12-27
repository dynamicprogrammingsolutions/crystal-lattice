"""Find the CLI by its Bonjour name and call the advertised HTTP endpoint."""

import json
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

from zeroconf import Zeroconf


with Zeroconf() as discovery:
    service = discovery.get_service_info(
        "_http._tcp.local.", "crystal-test._http._tcp.local.", timeout=150_000
    )
    if service is None:
        raise RuntimeError("The CLI did not advertise its HTTP service")
    host = service.parsed_addresses()[0]
    # Registration happens during FastAPI startup, before Uvicorn listens.
    # Wait only for that listener, always using the advertised address.
    deadline = monotonic() + 10
    while True:
        try:
            with urlopen(
                f"http://{host}:{service.port}/api/hello", timeout=5
            ) as response:
                print(json.dumps(json.load(response)))
            break
        except URLError as exc:
            if (
                not isinstance(exc.reason, ConnectionRefusedError)
                or monotonic() >= deadline
            ):
                raise
            sleep(0.2)
