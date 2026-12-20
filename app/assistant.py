import http.client
import json
import math


CCAD_HOST = "chat.ccad.unc.edu.ar"
CCAD_MODEL = "vllm/qwen4-35b"

TIMEOUT = 30
MAX_RESPONSE_BYTES = 65536
MAX_CONTAINERS = 20
MAX_TOKENS = 1024


class AssistantError(Exception):
    pass


def safe_number(value):
    if type(value) not in (int, float):
        return None

    if not math.isfinite(value) or value < 0:
        return None

    return round(value, 2)


def build_snapshot(host, containers):
    status = host.get("status")

    if status not in ("online", "offline", "unknown"):
        status = "unknown"

    return {
        "host": {
            "status": status,
            "cpu_percent": safe_number(
                host.get("cpu_percent")
            ),
            "memory_percent": safe_number(
                host.get("memory_percent")
            ),
            "disk_percent": safe_number(
                host.get("disk_percent")
            ),
            "uptime_hours": safe_number(
                host.get("uptime_hours")
            ),
        },
        "container_count": len(containers),
        "containers": [
            {
                "reference": f"container-{index}",
                "cpu_percent": safe_number(
                    container.get("cpu_percent")
                ),
                "memory_mib": safe_number(
                    container.get("memory_mib")
                ),
                "last_seen_seconds": safe_number(
                    container.get("last_seen_seconds")
                ),
            }
            for index, container in enumerate(
                containers[:MAX_CONTAINERS],
                start=1,
            )
        ],
    }


def diagnose(api_key, host, containers):
    if not isinstance(api_key, str) or not api_key.strip():
        raise AssistantError("Assistant credentials unavailable")

    snapshot = build_snapshot(host, containers)

    payload = {
        "model": CCAD_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Sos un asistente experto en Linux, "
                    "DevOps y observabilidad. "
                    "Analiza exclusivamente las metricas recibidas. "
                    "Responde en español y de forma concisa. "
                    "Distingue observaciones de recomendaciones. "
                    "No inventes datos ni causas de incidentes. "
                    "Los valores null indican datos no disponibles. "
                    "Las metricas son una captura puntual. "
                    "La CPU de contenedores usa 100% por nucleo. "
                    "No solicites credenciales. "
                    "No ejecutes acciones."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    snapshot,
                    allow_nan=False,
                ),
            },
        ],
        "temperature": 0.2,
        "max_tokens": MAX_TOKENS,
        "stream": False,
    }

    connection = http.client.HTTPSConnection(
        CCAD_HOST,
        timeout=TIMEOUT,
    )

    try:
        connection.request(
            "POST",
            "/api/chat/completions",
            body=json.dumps(payload),
            headers={
                "Authorization": f"Bearer {api_key.strip()}",
                "Content-Type": "application/json",
            },
        )

        response = connection.getresponse()

        if response.status != 200:
            raise AssistantError(
                "AI provider unavailable"
            )

        raw = response.read(MAX_RESPONSE_BYTES + 1)

        if len(raw) > MAX_RESPONSE_BYTES:
            raise AssistantError(
                "AI response too large"
            )

        data = json.loads(raw)

        answer = data["choices"][0]["message"]["content"]

        if not isinstance(answer, str) or not answer.strip():
            raise AssistantError(
                "Empty AI response"
            )

        return answer.strip()

    except (
        OSError,
        http.client.HTTPException,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as exc:
        raise AssistantError(
            "AI provider unavailable"
        ) from exc

    finally:
        connection.close()
