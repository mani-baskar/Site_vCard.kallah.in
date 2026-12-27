# KALLAH VCard Studio · DEV

Maintain the website for [vcard.kallah.in](https://vcard.kallah.in/) in this directory on the `v01` branch of `mani-baskar/Site_vCard.kallah.in`. The [design catalogue](../templates) is preserved separately. Changes to those original designs do not affect this release.

## What to edit

| Path | Contents |
|---|---|
| [themes](themes) | t001–t021, each with an HTML renderer, sample A.json and artwork |
| [gallery](gallery) | Gallery records and thumbnails. The packer adds t021 to the original 20 entries. |
| [api/vCard/web](api/vCard/web) | Access page, browsing, checkout, dashboard, editor and preview UI |
| [api/vCard](api/vCard) | Website service, theme packer, publishing, metadata, stand tools and PHP handler |
| [fonts](fonts) | DM Sans font files and licence |
| [domain/index.php](domain/index.php) | Public entry point |
| [private/stage](private/stage) | DEV stage marker only |
| [api/app](api/app) | Reference copy of the shared V05 app mount at the time of this release |

## Local build and tests

Use Python 3.12 and libwebp 1.6.0 to reproduce the 27 December 2026 DEV package. From the repository root, in a virtual environment, run the following commands in a POSIX shell. The build reads only local files. Use a fresh output directory outside this checkout.

```sh
python -m pip install -r studio/requirements.txt
python studio/build.py ../kallah-vcard-dev-build
PYTHONPATH="$PWD/studio/api" \
VCARD_ASSETS="$PWD/../kallah-vcard-dev-build/private/assets" \
VCARD_SCHEMA="$PWD/studio/api/vCard/tests/fixture.ddl" \
python -m unittest vCard.tests.test_vcard
```

The build checks the local packer and verifies [all 105 output hashes](release.sha256) before keeping the output. These cover 90 assets, 12 runtime files, the PHP handler, DEV marker and domain entry. If the source intentionally changes, review the resulting differences before updating the release manifest and any changed packer hash. Tests run against temporary SQLite databases with a local test issuer. The fixture contains no accounts or keys.

## Hosting boundary

This is a source repository. A push performs no hosting deployment. Serve only the domain entry from the document root. Keep the generated private directory outside it. The API overlay runs with the shared [V05 service](https://github.com/dnatechy/App_api.kallah.in/tree/cb38d93ef28493d1afea360d7180a781264b429f), the existing Admin OTP adapter and the [DEV database migration](https://github.com/mani-baskar/Core_Kallah_Backend/tree/v01/database/v1.1.0/DEV). Compare the shared app factory against the current service before any separate deployment to preserve unrelated routes. The [service notes](api/vCard/README.md) explain DEV behaviour.

Keep secrets, active configuration, customer data, uploads, activation lists, QR exports, caches and backups outside Git. Use only approved examples in themes and previews. No external checkout, live database, customer records or hosting key is needed to reproduce this build.
