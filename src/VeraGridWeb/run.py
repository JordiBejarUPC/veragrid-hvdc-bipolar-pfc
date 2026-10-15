# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import argparse
import sys
from typing import List
import uvicorn

from VeraGridWeb.__version__ import __VeraGridWeb_VERSION__
from VeraGridWeb.main import app
from VeraGridWeb.settings import WebGatewaySettings, WebGatewaySettingsRegistry


def parse_backends_argument(backend_str: str) -> List[str]:
    """
    Parse a comma-separated list of backend URLs.

    :param backend_str: Raw backend URLs string.
    :return: Cleaned list of backend URL strings.
    """
    raw_parts: List[str] = backend_str.split(",")
    cleaned_backends: List[str] = list()

    for part in raw_parts:
        trimmed: str = part.strip()
        if len(trimmed) > 0:
            cleaned_backends.append(trimmed.rstrip("/"))
        else:
            pass

    if len(cleaned_backends) == 0:
        cleaned_backends.append("http://127.0.0.1:8000")
    else:
        pass

    return cleaned_backends


def start_web_gateway(host: str = "0.0.0.0",
                      port: int = 3000,
                      backends: str = "http://127.0.0.1:8000",
                      timeout: float = 60.0,
                      server_api_key: str = "") -> None:
    """
    Configure and launch the VeraGridWeb gateway application.

    :param host: Network interface to bind to.
    :param port: TCP port for the web interface.
    :param backends: Comma-separated VeraGridServer backend URLs.
    :param timeout: Forwarding HTTP timeout in seconds.
    :param server_api_key: Private VeraGridServer API key.
    :return: None.
    """
    settings: WebGatewaySettings = WebGatewaySettingsRegistry.get_settings()
    backend_list: List[str] = parse_backends_argument(backend_str=backends)

    settings.set_host(host=host)
    settings.set_port(port=port)
    settings.set_timeout(timeout=timeout)
    settings.server_api_key = server_api_key
    settings.set_backends(backends=backend_list)

    display_host: str = "127.0.0.1" if host == "0.0.0.0" else host
    backends_display: str = ", ".join(settings.get_backends())

    print(f"""
======================================================================
  VeraGridWeb v{__VeraGridWeb_VERSION__} (Web Frontend & Gateway)
======================================================================
  Web UI:     http://{display_host}:{port}/app
  Local bind: http://{host}:{port}
  Backends:   {backends_display}
======================================================================
""")

    uvicorn.run(app, host=host, port=port)


def main() -> None:
    """
    CLI entry point for VeraGridWeb.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description="VeraGrid Web Frontend and Multi-Backend Gateway"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host network interface to bind web server (default 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=3000,
        help="TCP port to serve the web application (default 3000)",
    )
    parser.add_argument(
        "--backends",
        "--backend",
        "--server-url",
        type=str,
        default="http://127.0.0.1:8000",
        help="Comma-separated VeraGridServer backend URLs (default http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=60.0,
        help="Proxy request timeout in seconds (default 60.0)",
    )

    parser.add_argument("--server-api-key", default="", help="VeraGridServer API key")

    args: argparse.Namespace = parser.parse_args()

    start_web_gateway(
        host=args.host,
        port=args.port,
        backends=args.backends,
        timeout=args.timeout,
        server_api_key=args.server_api_key,
    )


if __name__ == "__main__":
    main()
