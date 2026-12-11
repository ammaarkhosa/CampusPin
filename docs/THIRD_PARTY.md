# Third-party software and map data

| Component | Version and use | Distribution and license |
| --- | --- | --- |
| Bootstrap | 5.3.3, local CSS and bundled JS for the collapsible navbar | [Published bootstrap package](https://registry.npmjs.org/bootstrap/-/bootstrap-5.3.3.tgz), [included MIT license](../static/vendor/bootstrap/LICENSE) |
| Popper | Included in the Bootstrap JS bundle | MIT, license notices in [bundled JS](../static/vendor/bootstrap/bootstrap.bundle.min.js) |
| Leaflet | 1.9.4, local CSS, JS and marker/layer images | [Published leaflet package](https://registry.npmjs.org/leaflet/-/leaflet-1.9.4.tgz), [included BSD-2-Clause license](../static/vendor/leaflet/LICENSE) |
| OpenStreetMap | Street tiles requested by the browser for the visible map | [Copyright and attribution](https://www.openstreetmap.org/copyright), [tile service policy](https://operations.osmfoundation.org/policies/tiles/) |

Vendor files are extracted from the release packages linked above. Bootstrap assets come from dist/css and dist/js. Leaflet assets and images come from dist. Map attribution appears on the Leaflet map and picker. No API key, bulk prefetch or offline tile archive is used.

Python package pins are in [requirements.txt](../requirements.txt). pip installs each distribution with its own license metadata in the virtual environment. SQLite ships with Python. Playwright is an optional browser testing tool, installed separately.
