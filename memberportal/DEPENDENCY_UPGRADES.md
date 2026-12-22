# Backend dependency major-version review

Reviewed against stable PyPI releases on 2026-12-23. `pyproject.toml` remains the canonical manifest and `uv.lock` the frozen resolution.

## Direct production dependencies

| Dependency | Resolved before | Latest stable | Result |
|---|---:|---:|---|
| Django | 6.0.8 | 6.1.4 | Same major; retained `<6.1` because django-prometheus 2.5.0 requires Django `<6.1` |
| requests | 2.34.2 | 2.34.2 | Current major |
| stripe | 15.6.1 | 17.2.0 | Upgraded to 17.2.0 |
| humanize | 4.16.0 | 4.17.0 | Current major |
| django-constance | 4.5.0 | 4.5.0 | Current major |
| django-picklefield | 3.4.0 | 3.4.0 | Current major |
| django-cors-headers | 4.9.0 | 4.9.0 | Current major |
| djangorestframework | 3.16.1 | 3.18.3 | Current major |
| djangorestframework-simplejwt | 5.5.1 | 5.5.1 | Current major |
| django-csp | 4.0 | 4.0 | Current major |
| sentry-sdk | 2.74.0 | 3.1.0 | Upgraded to 3.1.0 |
| mysqlclient | 2.2.8 | 2.3.2 | Current major |
| mailchimp-marketing | 3.0.80 (Git source) | 3.0.81 (PyPI) | Current major; Git source retained as required by the manifest |
| channels | 4.3.2 | 4.3.2 | Current major |
| daphne | 4.2.3 | 4.2.3 | Current major |
| cbor2 | 6.2.1 | 6.3.0 | Current major |
| zeroconf | 0.154.0 | 0.154.1 | Pre-1.0; no new major |
| postmarker | 1.0 | 4.0.2 | Upgraded to 4.0.2 |
| channels-redis | 4.3.0 | 4.3.0 | Current major |
| ics | 0.7.2 | 0.7.3 | Pre-1.0; no new major |
| python-http-client | 3.3.7 | 3.3.7 | Current major |
| pwned-passwords-django | 5.2.0 | 5.2.0 | Current major |
| celery | 5.7.0 | 5.7.0 | Current major |
| django-celery-results | 2.6.0 | 2.6.0 | Current major |
| django-celery-beat | 2.9.0 | 2.9.0 | Current major; cron-descriptor remains below 2 in the lock |
| redis | 8.1.0 | 8.2.1 | Current major |
| twilio | 9.13.2 | 9.14.1 | Current major |
| phonenumberslite | 9.0.30 | 9.0.46 | Current major |
| django-prometheus | 2.5.0 | 2.5.0 | Current major |
| psycopg2-binary | 2.9.11 | 2.9.13 | Current major |
| django-oidc-provider | 0.9.0 | 1.1.0 | Upgraded to 1.1.0 |
| djangorestframework-api-key | 3.1.0 | 3.1.0 | Current major |
| prometheus-client | 0.26.0 | 0.27.0 | Pre-1.0; no new major |
| python-dateutil | 2.9.0.post0 | 4.0.0 | Deferred: Celery 5.7.0 requires exactly `python-dateutil==2.9.0.post0` |
| django-import-export | 4.4.8 | 4.4.8 | Current major |
| nh3 | 0.3.5 | 0.3.8 | Pre-1.0; no new major |
| Pillow | 12.3.0 | 13.0.0 | Upgraded to 13.0.0 |
| docuseal | 1.0.9 | 1.0.10 | Current major |
| django-health-check | 4.8.0 | 4.11.4 | Current major |

## Direct development dependencies

| Dependency | Resolved before | Latest stable | Result |
|---|---:|---:|---|
| coverage | 7.17.2 | 7.18.0 | Current major |
| pre-commit | 4.7.0 | 4.7.0 | Current major |

No Python runtime baseline change was required. The repository does not maintain a backend `requirements.txt` export; `docs/requirements.txt` belongs to the documentation build and is outside backend dependency scope.
