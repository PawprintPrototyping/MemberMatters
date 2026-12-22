# Backend dependency and Django ecosystem review

Reviewed against stable PyPI release metadata on 2026-12-22 UTC. `pyproject.toml` remains the canonical backend manifest and `uv.lock` the frozen resolution. The inventory covers all 39 direct production dependencies and both direct development dependencies. The general review upgrades dependencies when their leading release component advances; the Django ecosystem review also includes newer minor and patch releases and selects the newest mutually compatible stable set.

## Direct production dependencies

| Dependency | Base lock | Latest stable | Result |
|---|---:|---:|---|
| Django | 6.0.8 | 6.1.4 | Upgraded to 6.0.11, the newest stable release compatible with django-prometheus 2.5.0 and django-celery-beat 2.9.0 |
| requests | 2.34.2 | 2.34.2 | No major upgrade |
| stripe | 15.6.1 | 17.2.0 | Upgraded to 17.2.0 |
| humanize | 4.16.0 | 4.17.0 | No major upgrade |
| django-constance | 4.5.0 | 4.5.0 | No major upgrade |
| django-picklefield | 3.4.0 | 3.4.0 | No major upgrade |
| django-cors-headers | 4.9.0 | 4.9.0 | No major upgrade |
| djangorestframework | 3.18.3 | 3.18.3 | No major upgrade |
| djangorestframework-simplejwt | 5.5.1 | 5.5.1 | No major upgrade |
| django-csp | 4.0 | 4.0 | No major upgrade |
| sentry-sdk | 2.74.0 | 3.1.0 | Upgraded to 3.1.0 with Sentry 3 API, logging, and privacy compatibility changes |
| mysqlclient | 2.3.0 | 2.3.2 | No major upgrade |
| mailchimp-marketing | 3.0.80, Git commit `3305fa45` | 3.0.81 on PyPI | No major upgrade; retained the upstream Git source and locked commit |
| channels | 4.3.2 | 4.3.2 | No major upgrade |
| daphne | 4.2.3 | 4.2.3 | No major upgrade |
| cbor2 | 6.2.1 | 6.3.0 | No major upgrade |
| zeroconf | 0.154.0 | 0.154.1 | No stable 1.x release |
| postmarker | 1.0 | 4.0.2 | Upgraded to 4.0.2 |
| channels-redis | 4.3.0 | 4.3.0 | No major upgrade |
| ics | 0.7.3 | 0.7.3 | No stable 1.x release |
| python-http-client | 3.3.7 | 3.3.7 | No major upgrade |
| pwned-passwords-django | 5.2.0 | 5.2.0 | No major upgrade |
| celery | 5.7.0 | 5.7.0 | No major upgrade |
| django-celery-results | 2.6.0 | 2.6.0 | No major upgrade |
| django-celery-beat | 2.9.0 | 2.9.0 | No major upgrade; retained cron-descriptor 1.4.5 below 2 |
| redis | 8.1.0 | 8.2.1 | No major upgrade |
| twilio | 9.13.0 | 9.14.1 | No major upgrade |
| phonenumberslite | 9.0.43 | 9.0.46 | No major upgrade |
| django-prometheus | 2.5.0 | 2.5.0 | No major upgrade |
| psycopg2-binary | 2.9.13 | 2.9.13 | No major upgrade |
| django-oidc-provider | 0.9.0 | 1.1.0 | Upgraded to 1.1.0 with provider CORS disabled in favor of django-cors-headers |
| djangorestframework-api-key | 3.1.0 | 3.1.0 | No major upgrade |
| prometheus-client | 0.26.0 | 0.27.0 | No stable 1.x release |
| python-dateutil | 2.9.0.post0 | 4.0.0 | Deferred: Celery 5.7.0 requires exactly `python-dateutil==2.9.0.post0` |
| django-import-export | 4.4.4 | 4.4.8 | Upgraded to 4.4.8 |
| nh3 | 0.3.7 | 0.3.8 | No stable 1.x release |
| Pillow | 12.3.0 | 13.0.0 | Upgraded to 13.0.0 |
| docuseal | 1.0.9 | 1.0.10 | No major upgrade |
| django-health-check | 4.8.0 | 4.11.4 | Upgraded to 4.11.4 |

## Direct Django ecosystem compatibility

The direct Django ecosystem includes Django itself, packages installed as Django applications or middleware, REST framework extensions, and the Channels/Daphne ASGI stack. The table records every such direct dependency; Celery and Redis remain in the complete production inventory above because they are framework-independent.

| Dependency | Base lock | Latest stable | Final result |
|---|---:|---:|---|
| Django | 6.0.8 | 6.1.4 | 6.0.11; newest mutually compatible stable release |
| django-constance | 4.5.0 | 4.5.0 | Already latest |
| django-picklefield | 3.4.0 | 3.4.0 | Already latest |
| django-cors-headers | 4.9.0 | 4.9.0 | Already latest |
| djangorestframework | 3.18.3 | 3.18.3 | Already latest |
| djangorestframework-simplejwt | 5.5.1 | 5.5.1 | Already latest |
| django-csp | 4.0 | 4.0 | Already latest |
| channels | 4.3.2 | 4.3.2 | Already latest |
| daphne | 4.2.3 | 4.2.3 | Already latest |
| channels-redis | 4.3.0 | 4.3.0 | Already latest |
| pwned-passwords-django | 5.2.0 | 5.2.0 | Already latest |
| django-celery-results | 2.6.0 | 2.6.0 | Already latest |
| django-celery-beat | 2.9.0 | 2.9.0 | Already latest; requires Django below 6.1 and cron-descriptor below 2 |
| django-prometheus | 2.5.0 | 2.5.0 | Already latest; requires Django below 6.1 |
| django-oidc-provider | 0.9.0 | 1.1.0 | Upgraded to 1.1.0 |
| djangorestframework-api-key | 3.1.0 | 3.1.0 | Already latest |
| django-import-export | 4.4.4 | 4.4.8 | Upgraded to 4.4.8 |
| django-health-check | 4.8.0 | 4.11.4 | Upgraded to 4.11.4 |

## Direct development dependencies

| Dependency | Base lock | Latest stable | Result |
|---|---:|---:|---|
| coverage | 7.17.2 | 7.18.0 | No major upgrade |
| pre-commit | 4.7.0 | 4.7.0 | No major upgrade |

## Implemented upgrade compatibility

- **Stripe 17.2.0:** Stripe 16 removes `StripeObject.request`, renames `Reversal`, and changes service path argument handling. MemberMatters uses none of the removed APIs and already passes legacy resource path IDs positionally. Stripe 17 no longer preserves API keys in pickled Stripe objects; MemberMatters does not pickle Stripe objects.
- **sentry-sdk 3.1.0:** The Sentry 2-to-3 migration removes `push_scope`, changes logging defaults, enables stack traces on messages, and broadens default data collection. MemberMatters now uses `new_scope`, keeps INFO breadcrumbs and ERROR events without the new log stream, disables automatic message stack traces, and explicitly opts out of sensitive data categories.
- **postmarker 4.0.2:** Postmarker 4 retains the `PostmarkClient.emails.send` interface used by `services/email_backends.py`. The existing backend handles both Postmark `ClientError` responses and general transport exceptions.
- **django-oidc-provider 1.1.0:** Version 1.1 supports Python 3.14 and Django 6.0. Its migrations remain compatible with the project, and `OIDC_CORS_ENABLE = False` keeps the existing django-cors-headers policy authoritative.
- **Pillow 13.0.0:** Pillow 13 requires Python 3.11 or newer. The unchanged Python 3.14 baseline is supported, and MemberMatters does not reference the image APIs removed in Pillow 13.
- **Django 6.0.11:** The [6.0.9](https://docs.djangoproject.com/en/6.0/releases/6.0.9/), [6.0.10](https://docs.djangoproject.com/en/6.0/releases/6.0.10/), and [6.0.11](https://docs.djangoproject.com/en/6.0/releases/6.0.11/) patch releases contain security and regression fixes without a feature-level compatibility change. MemberMatters does not use the backward-incompatible GeoDjango byte-raster lookup covered by 6.0.9.
- **django-import-export 4.4.8:** The [4.4 changelog](https://django-import-export.readthedocs.io/en/latest/changelog.html#id1) records data-integrity and temporary-file authorization fixes in 4.4.6 and 4.4.7. With 4.4.8 installed, Django startup reported that the declared `state` resource field was ignored because it was omitted from the `Meta.fields` allowlist, so the unused declaration and dehydrator were removed while preserving the existing export columns. The remaining `ImportExportModelAdmin`, `ModelResource`, `Field`, and `ForeignKeyWidget` interfaces remain supported.
- **django-health-check 4.11.4:** [PyPI metadata](https://pypi.org/project/django-health-check/4.11.4/) declares Django 6 and Python 3.14 support, matching the unchanged project runtime. The existing `HealthCheckView.as_view(checks=...)` routes and configured checks remain supported; the [4.11 release notes](https://github.com/codingjoe/django-health-check/releases/tag/4.11.0) describe the new shared-cache, bearer-authentication, and remote-check features as additive.

## Deferred and out-of-scope versions

- **python-dateutil 4.0.0:** Deferred because Celery 5.7.0 declares the exact requirement `python-dateutil==2.9.0.post0`. The frozen dependency tree therefore keeps 2.9.0.post0.
- **Django 6.1.4:** Deferred because the latest [django-prometheus 2.5.0](https://pypi.org/project/django-prometheus/2.5.0/) declares `Django!=5.0.*,<6.1,>=4.2` and the latest [django-celery-beat 2.9.0](https://pypi.org/project/django-celery-beat/2.9.0/) declares `Django<6.1,>=2.2`. Django 6.0.11 is the newest stable release satisfying both constraints.

No Python runtime baseline change was required. The repository does not maintain a backend `requirements.txt` export; `docs/requirements.txt` belongs to the documentation build and is outside backend dependency scope.
