"""Delete expired scratch apps.

Every ConfigMap and Secret labeled scratch.igou.io/app expires at its
scratch.igou.io/expires-at annotation (RFC 3339 with an offset), at most
30 days after creation, or 7 days after creation when the annotation is
missing or invalid.
"""
from datetime import datetime, timedelta, timezone

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

NAMESPACE = "scratch"
LABEL = "scratch.igou.io/app"
EXPIRES = "scratch.igou.io/expires-at"
DEFAULT_TTL = timedelta(days=7)
MAX_TTL = timedelta(days=30)


def deadline(meta):
    created = meta.creation_timestamp
    try:
        expires = datetime.fromisoformat((meta.annotations or {})[EXPIRES])
        if expires.tzinfo is None:
            raise ValueError("expiry has no offset")
    except (KeyError, ValueError):
        expires = created + DEFAULT_TTL
    return min(expires, created + MAX_TTL)


def main():
    config.load_incluster_config()
    api = client.CoreV1Api()
    now = datetime.now(timezone.utc)
    kinds = (
        ("configmap", api.list_namespaced_config_map, api.delete_namespaced_config_map),
        ("secret", api.list_namespaced_secret, api.delete_namespaced_secret),
    )
    for kind, list_objects, delete_object in kinds:
        for item in list_objects(NAMESPACE, label_selector=LABEL).items:
            meta = item.metadata
            if deadline(meta) > now:
                continue
            print(f"deleting {kind}/{meta.name} app={meta.labels[LABEL]}", flush=True)
            try:
                delete_object(meta.name, NAMESPACE)
            except ApiException as err:
                if err.status != 404:
                    raise


if __name__ == "__main__":
    main()
