# Dropped URL plan (Variant A)

Wes chose Variant A on Dec 30, 2026. GitHub Pages cannot send 410.
The US-only production deploy stops publishing these 239 URLs, so they return 404.
A real 410 needs Cloudflare. This file does not change Cloudflare, DNS, or GitHub Pages settings.

## Variant A: 410 every dropped URL

All 239 dropped sitemap URLs return 410. Country, world, and state pages are gone.

## Variant B: state pages 301 to /

The 52 US state pages 301 to `https://everydebtclock.com/`. Country and world pages stay 410.

A 301 is also listed for `/countries/united-states/`, which is the US clock itself. That URL is not one of the 239 sitemap drops.

Dropped sitemap URLs: 239. Variant A is the chosen plan.

### Variant A

| Path | Action | Target |
|---|---|---|
| `/states/alabama/` | 410 |  |
| `/states/alaska/` | 410 |  |
| `/states/arizona/` | 410 |  |
| `/states/arkansas/` | 410 |  |
| `/states/california/` | 410 |  |
| `/states/colorado/` | 410 |  |
| `/states/connecticut/` | 410 |  |
| `/states/delaware/` | 410 |  |
| `/states/district-of-columbia/` | 410 |  |
| `/states/florida/` | 410 |  |
| `/states/georgia/` | 410 |  |
| `/states/hawaii/` | 410 |  |
| `/states/idaho/` | 410 |  |
| `/states/illinois/` | 410 |  |
| `/states/indiana/` | 410 |  |
| `/states/iowa/` | 410 |  |
| `/states/kansas/` | 410 |  |
| `/states/kentucky/` | 410 |  |
| `/states/louisiana/` | 410 |  |
| `/states/maine/` | 410 |  |
| `/states/maryland/` | 410 |  |
| `/states/massachusetts/` | 410 |  |
| `/states/michigan/` | 410 |  |
| `/states/minnesota/` | 410 |  |
| `/states/mississippi/` | 410 |  |
| `/states/missouri/` | 410 |  |
| `/states/montana/` | 410 |  |
| `/states/nebraska/` | 410 |  |
| `/states/nevada/` | 410 |  |
| `/states/new-hampshire/` | 410 |  |
| `/states/new-jersey/` | 410 |  |
| `/states/new-mexico/` | 410 |  |
| `/states/new-york/` | 410 |  |
| `/states/north-carolina/` | 410 |  |
| `/states/north-dakota/` | 410 |  |
| `/states/ohio/` | 410 |  |
| `/states/oklahoma/` | 410 |  |
| `/states/oregon/` | 410 |  |
| `/states/pennsylvania/` | 410 |  |
| `/states/rhode-island/` | 410 |  |
| `/states/south-carolina/` | 410 |  |
| `/states/south-dakota/` | 410 |  |
| `/states/tennessee/` | 410 |  |
| `/states/texas/` | 410 |  |
| `/states/utah/` | 410 |  |
| `/states/vermont/` | 410 |  |
| `/states/virginia/` | 410 |  |
| `/states/washington/` | 410 |  |
| `/states/west-virginia/` | 410 |  |
| `/states/wisconsin/` | 410 |  |
| `/states/wyoming/` | 410 |  |
| `/states/` | 410 |  |
| `/countries/argentina/` | 410 |  |
| `/countries/australia/` | 410 |  |
| `/countries/austria/` | 410 |  |
| `/countries/bangladesh/` | 410 |  |
| `/countries/belgium/` | 410 |  |
| `/countries/brazil/` | 410 |  |
| `/countries/bulgaria/` | 410 |  |
| `/countries/canada/` | 410 |  |
| `/countries/chile/` | 410 |  |
| `/countries/china/` | 410 |  |
| `/countries/croatia/` | 410 |  |
| `/countries/cyprus/` | 410 |  |
| `/countries/czechia/` | 410 |  |
| `/countries/denmark/` | 410 |  |
| `/countries/egypt/` | 410 |  |
| `/countries/estonia/` | 410 |  |
| `/countries/finland/` | 410 |  |
| `/countries/france/` | 410 |  |
| `/countries/germany/` | 410 |  |
| `/countries/ghana/` | 410 |  |
| `/countries/greece/` | 410 |  |
| `/countries/hungary/` | 410 |  |
| `/countries/india/` | 410 |  |
| `/countries/indonesia/` | 410 |  |
| `/countries/ireland/` | 410 |  |
| `/countries/italy/` | 410 |  |
| `/countries/japan/` | 410 |  |
| `/countries/kenya/` | 410 |  |
| `/countries/latvia/` | 410 |  |
| `/countries/lithuania/` | 410 |  |
| `/countries/luxembourg/` | 410 |  |
| `/countries/malaysia/` | 410 |  |
| `/countries/malta/` | 410 |  |
| `/countries/mexico/` | 410 |  |
| `/countries/netherlands/` | 410 |  |
| `/countries/nigeria/` | 410 |  |
| `/countries/norway/` | 410 |  |
| `/countries/peru/` | 410 |  |
| `/countries/poland/` | 410 |  |
| `/countries/portugal/` | 410 |  |
| `/countries/qatar/` | 410 |  |
| `/countries/romania/` | 410 |  |
| `/countries/russia/` | 410 |  |
| `/countries/saudi-arabia/` | 410 |  |
| `/countries/singapore/` | 410 |  |
| `/countries/slovakia/` | 410 |  |
| `/countries/slovenia/` | 410 |  |
| `/countries/south-africa/` | 410 |  |
| `/countries/south-korea/` | 410 |  |
| `/countries/spain/` | 410 |  |
| `/countries/sweden/` | 410 |  |
| `/countries/switzerland/` | 410 |  |
| `/countries/taiwan/` | 410 |  |
| `/countries/thailand/` | 410 |  |
| `/countries/turkey/` | 410 |  |
| `/countries/united-kingdom/` | 410 |  |
| `/countries/` | 410 |  |
| `/world/` | 410 |  |
| `/countries/albania/` | 410 |  |
| `/countries/algeria/` | 410 |  |
| `/countries/andorra/` | 410 |  |
| `/countries/angola/` | 410 |  |
| `/countries/antigua-and-barbuda/` | 410 |  |
| `/countries/armenia/` | 410 |  |
| `/countries/aruba/` | 410 |  |
| `/countries/azerbaijan/` | 410 |  |
| `/countries/bahrain/` | 410 |  |
| `/countries/barbados/` | 410 |  |
| `/countries/belarus/` | 410 |  |
| `/countries/belize/` | 410 |  |
| `/countries/benin/` | 410 |  |
| `/countries/bhutan/` | 410 |  |
| `/countries/bolivia/` | 410 |  |
| `/countries/bosnia-and-herzegovina/` | 410 |  |
| `/countries/botswana/` | 410 |  |
| `/countries/brunei/` | 410 |  |
| `/countries/burkina-faso/` | 410 |  |
| `/countries/burundi/` | 410 |  |
| `/countries/cabo-verde/` | 410 |  |
| `/countries/cambodia/` | 410 |  |
| `/countries/cameroon/` | 410 |  |
| `/countries/central-african-republic/` | 410 |  |
| `/countries/chad/` | 410 |  |
| `/countries/colombia/` | 410 |  |
| `/countries/comoros/` | 410 |  |
| `/countries/costa-rica/` | 410 |  |
| `/countries/cote-divoire/` | 410 |  |
| `/countries/democratic-republic-of-the-congo/` | 410 |  |
| `/countries/djibouti/` | 410 |  |
| `/countries/dominica/` | 410 |  |
| `/countries/dominican-republic/` | 410 |  |
| `/countries/el-salvador/` | 410 |  |
| `/countries/equatorial-guinea/` | 410 |  |
| `/countries/eswatini/` | 410 |  |
| `/countries/ethiopia/` | 410 |  |
| `/countries/fiji/` | 410 |  |
| `/countries/gabon/` | 410 |  |
| `/countries/georgia/` | 410 |  |
| `/countries/grenada/` | 410 |  |
| `/countries/guatemala/` | 410 |  |
| `/countries/guinea/` | 410 |  |
| `/countries/guinea-bissau/` | 410 |  |
| `/countries/guyana/` | 410 |  |
| `/countries/haiti/` | 410 |  |
| `/countries/honduras/` | 410 |  |
| `/countries/hong-kong/` | 410 |  |
| `/countries/iceland/` | 410 |  |
| `/countries/iran/` | 410 |  |
| `/countries/iraq/` | 410 |  |
| `/countries/israel/` | 410 |  |
| `/countries/jamaica/` | 410 |  |
| `/countries/jordan/` | 410 |  |
| `/countries/kazakhstan/` | 410 |  |
| `/countries/kiribati/` | 410 |  |
| `/countries/kosovo/` | 410 |  |
| `/countries/kuwait/` | 410 |  |
| `/countries/kyrgyzstan/` | 410 |  |
| `/countries/laos/` | 410 |  |
| `/countries/lesotho/` | 410 |  |
| `/countries/liberia/` | 410 |  |
| `/countries/libya/` | 410 |  |
| `/countries/liechtenstein/` | 410 |  |
| `/countries/madagascar/` | 410 |  |
| `/countries/malawi/` | 410 |  |
| `/countries/maldives/` | 410 |  |
| `/countries/mali/` | 410 |  |
| `/countries/marshall-islands/` | 410 |  |
| `/countries/mauritania/` | 410 |  |
| `/countries/mauritius/` | 410 |  |
| `/countries/micronesia/` | 410 |  |
| `/countries/moldova/` | 410 |  |
| `/countries/mongolia/` | 410 |  |
| `/countries/montenegro/` | 410 |  |
| `/countries/morocco/` | 410 |  |
| `/countries/mozambique/` | 410 |  |
| `/countries/myanmar/` | 410 |  |
| `/countries/namibia/` | 410 |  |
| `/countries/nauru/` | 410 |  |
| `/countries/nepal/` | 410 |  |
| `/countries/new-zealand/` | 410 |  |
| `/countries/nicaragua/` | 410 |  |
| `/countries/niger/` | 410 |  |
| `/countries/north-macedonia/` | 410 |  |
| `/countries/oman/` | 410 |  |
| `/countries/pakistan/` | 410 |  |
| `/countries/palau/` | 410 |  |
| `/countries/panama/` | 410 |  |
| `/countries/papua-new-guinea/` | 410 |  |
| `/countries/paraguay/` | 410 |  |
| `/countries/philippines/` | 410 |  |
| `/countries/puerto-rico/` | 410 |  |
| `/countries/republic-of-the-congo/` | 410 |  |
| `/countries/rwanda/` | 410 |  |
| `/countries/saint-kitts-and-nevis/` | 410 |  |
| `/countries/saint-lucia/` | 410 |  |
| `/countries/saint-vincent-and-the-grenadines/` | 410 |  |
| `/countries/samoa/` | 410 |  |
| `/countries/san-marino/` | 410 |  |
| `/countries/serbia/` | 410 |  |
| `/countries/seychelles/` | 410 |  |
| `/countries/sierra-leone/` | 410 |  |
| `/countries/solomon-islands/` | 410 |  |
| `/countries/south-sudan/` | 410 |  |
| `/countries/sri-lanka/` | 410 |  |
| `/countries/sudan/` | 410 |  |
| `/countries/suriname/` | 410 |  |
| `/countries/sao-tome-and-principe/` | 410 |  |
| `/countries/tajikistan/` | 410 |  |
| `/countries/tanzania/` | 410 |  |
| `/countries/bahamas/` | 410 |  |
| `/countries/gambia/` | 410 |  |
| `/countries/timor-leste/` | 410 |  |
| `/countries/togo/` | 410 |  |
| `/countries/tonga/` | 410 |  |
| `/countries/trinidad-and-tobago/` | 410 |  |
| `/countries/tunisia/` | 410 |  |
| `/countries/turkmenistan/` | 410 |  |
| `/countries/tuvalu/` | 410 |  |
| `/countries/uganda/` | 410 |  |
| `/countries/ukraine/` | 410 |  |
| `/countries/united-arab-emirates/` | 410 |  |
| `/countries/uruguay/` | 410 |  |
| `/countries/uzbekistan/` | 410 |  |
| `/countries/vanuatu/` | 410 |  |
| `/countries/vietnam/` | 410 |  |
| `/countries/zambia/` | 410 |  |
| `/countries/zimbabwe/` | 410 |  |

### Variant B

| Path | Action | Target |
|---|---|---|
| `/states/alabama/` | 301 | https://everydebtclock.com/ |
| `/states/alaska/` | 301 | https://everydebtclock.com/ |
| `/states/arizona/` | 301 | https://everydebtclock.com/ |
| `/states/arkansas/` | 301 | https://everydebtclock.com/ |
| `/states/california/` | 301 | https://everydebtclock.com/ |
| `/states/colorado/` | 301 | https://everydebtclock.com/ |
| `/states/connecticut/` | 301 | https://everydebtclock.com/ |
| `/states/delaware/` | 301 | https://everydebtclock.com/ |
| `/states/district-of-columbia/` | 301 | https://everydebtclock.com/ |
| `/states/florida/` | 301 | https://everydebtclock.com/ |
| `/states/georgia/` | 301 | https://everydebtclock.com/ |
| `/states/hawaii/` | 301 | https://everydebtclock.com/ |
| `/states/idaho/` | 301 | https://everydebtclock.com/ |
| `/states/illinois/` | 301 | https://everydebtclock.com/ |
| `/states/indiana/` | 301 | https://everydebtclock.com/ |
| `/states/iowa/` | 301 | https://everydebtclock.com/ |
| `/states/kansas/` | 301 | https://everydebtclock.com/ |
| `/states/kentucky/` | 301 | https://everydebtclock.com/ |
| `/states/louisiana/` | 301 | https://everydebtclock.com/ |
| `/states/maine/` | 301 | https://everydebtclock.com/ |
| `/states/maryland/` | 301 | https://everydebtclock.com/ |
| `/states/massachusetts/` | 301 | https://everydebtclock.com/ |
| `/states/michigan/` | 301 | https://everydebtclock.com/ |
| `/states/minnesota/` | 301 | https://everydebtclock.com/ |
| `/states/mississippi/` | 301 | https://everydebtclock.com/ |
| `/states/missouri/` | 301 | https://everydebtclock.com/ |
| `/states/montana/` | 301 | https://everydebtclock.com/ |
| `/states/nebraska/` | 301 | https://everydebtclock.com/ |
| `/states/nevada/` | 301 | https://everydebtclock.com/ |
| `/states/new-hampshire/` | 301 | https://everydebtclock.com/ |
| `/states/new-jersey/` | 301 | https://everydebtclock.com/ |
| `/states/new-mexico/` | 301 | https://everydebtclock.com/ |
| `/states/new-york/` | 301 | https://everydebtclock.com/ |
| `/states/north-carolina/` | 301 | https://everydebtclock.com/ |
| `/states/north-dakota/` | 301 | https://everydebtclock.com/ |
| `/states/ohio/` | 301 | https://everydebtclock.com/ |
| `/states/oklahoma/` | 301 | https://everydebtclock.com/ |
| `/states/oregon/` | 301 | https://everydebtclock.com/ |
| `/states/pennsylvania/` | 301 | https://everydebtclock.com/ |
| `/states/rhode-island/` | 301 | https://everydebtclock.com/ |
| `/states/south-carolina/` | 301 | https://everydebtclock.com/ |
| `/states/south-dakota/` | 301 | https://everydebtclock.com/ |
| `/states/tennessee/` | 301 | https://everydebtclock.com/ |
| `/states/texas/` | 301 | https://everydebtclock.com/ |
| `/states/utah/` | 301 | https://everydebtclock.com/ |
| `/states/vermont/` | 301 | https://everydebtclock.com/ |
| `/states/virginia/` | 301 | https://everydebtclock.com/ |
| `/states/washington/` | 301 | https://everydebtclock.com/ |
| `/states/west-virginia/` | 301 | https://everydebtclock.com/ |
| `/states/wisconsin/` | 301 | https://everydebtclock.com/ |
| `/states/wyoming/` | 301 | https://everydebtclock.com/ |
| `/states/` | 301 | https://everydebtclock.com/ |
| `/countries/argentina/` | 410 |  |
| `/countries/australia/` | 410 |  |
| `/countries/austria/` | 410 |  |
| `/countries/bangladesh/` | 410 |  |
| `/countries/belgium/` | 410 |  |
| `/countries/brazil/` | 410 |  |
| `/countries/bulgaria/` | 410 |  |
| `/countries/canada/` | 410 |  |
| `/countries/chile/` | 410 |  |
| `/countries/china/` | 410 |  |
| `/countries/croatia/` | 410 |  |
| `/countries/cyprus/` | 410 |  |
| `/countries/czechia/` | 410 |  |
| `/countries/denmark/` | 410 |  |
| `/countries/egypt/` | 410 |  |
| `/countries/estonia/` | 410 |  |
| `/countries/finland/` | 410 |  |
| `/countries/france/` | 410 |  |
| `/countries/germany/` | 410 |  |
| `/countries/ghana/` | 410 |  |
| `/countries/greece/` | 410 |  |
| `/countries/hungary/` | 410 |  |
| `/countries/india/` | 410 |  |
| `/countries/indonesia/` | 410 |  |
| `/countries/ireland/` | 410 |  |
| `/countries/italy/` | 410 |  |
| `/countries/japan/` | 410 |  |
| `/countries/kenya/` | 410 |  |
| `/countries/latvia/` | 410 |  |
| `/countries/lithuania/` | 410 |  |
| `/countries/luxembourg/` | 410 |  |
| `/countries/malaysia/` | 410 |  |
| `/countries/malta/` | 410 |  |
| `/countries/mexico/` | 410 |  |
| `/countries/netherlands/` | 410 |  |
| `/countries/nigeria/` | 410 |  |
| `/countries/norway/` | 410 |  |
| `/countries/peru/` | 410 |  |
| `/countries/poland/` | 410 |  |
| `/countries/portugal/` | 410 |  |
| `/countries/qatar/` | 410 |  |
| `/countries/romania/` | 410 |  |
| `/countries/russia/` | 410 |  |
| `/countries/saudi-arabia/` | 410 |  |
| `/countries/singapore/` | 410 |  |
| `/countries/slovakia/` | 410 |  |
| `/countries/slovenia/` | 410 |  |
| `/countries/south-africa/` | 410 |  |
| `/countries/south-korea/` | 410 |  |
| `/countries/spain/` | 410 |  |
| `/countries/sweden/` | 410 |  |
| `/countries/switzerland/` | 410 |  |
| `/countries/taiwan/` | 410 |  |
| `/countries/thailand/` | 410 |  |
| `/countries/turkey/` | 410 |  |
| `/countries/united-kingdom/` | 410 |  |
| `/countries/` | 410 |  |
| `/world/` | 410 |  |
| `/countries/albania/` | 410 |  |
| `/countries/algeria/` | 410 |  |
| `/countries/andorra/` | 410 |  |
| `/countries/angola/` | 410 |  |
| `/countries/antigua-and-barbuda/` | 410 |  |
| `/countries/armenia/` | 410 |  |
| `/countries/aruba/` | 410 |  |
| `/countries/azerbaijan/` | 410 |  |
| `/countries/bahrain/` | 410 |  |
| `/countries/barbados/` | 410 |  |
| `/countries/belarus/` | 410 |  |
| `/countries/belize/` | 410 |  |
| `/countries/benin/` | 410 |  |
| `/countries/bhutan/` | 410 |  |
| `/countries/bolivia/` | 410 |  |
| `/countries/bosnia-and-herzegovina/` | 410 |  |
| `/countries/botswana/` | 410 |  |
| `/countries/brunei/` | 410 |  |
| `/countries/burkina-faso/` | 410 |  |
| `/countries/burundi/` | 410 |  |
| `/countries/cabo-verde/` | 410 |  |
| `/countries/cambodia/` | 410 |  |
| `/countries/cameroon/` | 410 |  |
| `/countries/central-african-republic/` | 410 |  |
| `/countries/chad/` | 410 |  |
| `/countries/colombia/` | 410 |  |
| `/countries/comoros/` | 410 |  |
| `/countries/costa-rica/` | 410 |  |
| `/countries/cote-divoire/` | 410 |  |
| `/countries/democratic-republic-of-the-congo/` | 410 |  |
| `/countries/djibouti/` | 410 |  |
| `/countries/dominica/` | 410 |  |
| `/countries/dominican-republic/` | 410 |  |
| `/countries/el-salvador/` | 410 |  |
| `/countries/equatorial-guinea/` | 410 |  |
| `/countries/eswatini/` | 410 |  |
| `/countries/ethiopia/` | 410 |  |
| `/countries/fiji/` | 410 |  |
| `/countries/gabon/` | 410 |  |
| `/countries/georgia/` | 410 |  |
| `/countries/grenada/` | 410 |  |
| `/countries/guatemala/` | 410 |  |
| `/countries/guinea/` | 410 |  |
| `/countries/guinea-bissau/` | 410 |  |
| `/countries/guyana/` | 410 |  |
| `/countries/haiti/` | 410 |  |
| `/countries/honduras/` | 410 |  |
| `/countries/hong-kong/` | 410 |  |
| `/countries/iceland/` | 410 |  |
| `/countries/iran/` | 410 |  |
| `/countries/iraq/` | 410 |  |
| `/countries/israel/` | 410 |  |
| `/countries/jamaica/` | 410 |  |
| `/countries/jordan/` | 410 |  |
| `/countries/kazakhstan/` | 410 |  |
| `/countries/kiribati/` | 410 |  |
| `/countries/kosovo/` | 410 |  |
| `/countries/kuwait/` | 410 |  |
| `/countries/kyrgyzstan/` | 410 |  |
| `/countries/laos/` | 410 |  |
| `/countries/lesotho/` | 410 |  |
| `/countries/liberia/` | 410 |  |
| `/countries/libya/` | 410 |  |
| `/countries/liechtenstein/` | 410 |  |
| `/countries/madagascar/` | 410 |  |
| `/countries/malawi/` | 410 |  |
| `/countries/maldives/` | 410 |  |
| `/countries/mali/` | 410 |  |
| `/countries/marshall-islands/` | 410 |  |
| `/countries/mauritania/` | 410 |  |
| `/countries/mauritius/` | 410 |  |
| `/countries/micronesia/` | 410 |  |
| `/countries/moldova/` | 410 |  |
| `/countries/mongolia/` | 410 |  |
| `/countries/montenegro/` | 410 |  |
| `/countries/morocco/` | 410 |  |
| `/countries/mozambique/` | 410 |  |
| `/countries/myanmar/` | 410 |  |
| `/countries/namibia/` | 410 |  |
| `/countries/nauru/` | 410 |  |
| `/countries/nepal/` | 410 |  |
| `/countries/new-zealand/` | 410 |  |
| `/countries/nicaragua/` | 410 |  |
| `/countries/niger/` | 410 |  |
| `/countries/north-macedonia/` | 410 |  |
| `/countries/oman/` | 410 |  |
| `/countries/pakistan/` | 410 |  |
| `/countries/palau/` | 410 |  |
| `/countries/panama/` | 410 |  |
| `/countries/papua-new-guinea/` | 410 |  |
| `/countries/paraguay/` | 410 |  |
| `/countries/philippines/` | 410 |  |
| `/countries/puerto-rico/` | 410 |  |
| `/countries/republic-of-the-congo/` | 410 |  |
| `/countries/rwanda/` | 410 |  |
| `/countries/saint-kitts-and-nevis/` | 410 |  |
| `/countries/saint-lucia/` | 410 |  |
| `/countries/saint-vincent-and-the-grenadines/` | 410 |  |
| `/countries/samoa/` | 410 |  |
| `/countries/san-marino/` | 410 |  |
| `/countries/serbia/` | 410 |  |
| `/countries/seychelles/` | 410 |  |
| `/countries/sierra-leone/` | 410 |  |
| `/countries/solomon-islands/` | 410 |  |
| `/countries/south-sudan/` | 410 |  |
| `/countries/sri-lanka/` | 410 |  |
| `/countries/sudan/` | 410 |  |
| `/countries/suriname/` | 410 |  |
| `/countries/sao-tome-and-principe/` | 410 |  |
| `/countries/tajikistan/` | 410 |  |
| `/countries/tanzania/` | 410 |  |
| `/countries/bahamas/` | 410 |  |
| `/countries/gambia/` | 410 |  |
| `/countries/timor-leste/` | 410 |  |
| `/countries/togo/` | 410 |  |
| `/countries/tonga/` | 410 |  |
| `/countries/trinidad-and-tobago/` | 410 |  |
| `/countries/tunisia/` | 410 |  |
| `/countries/turkmenistan/` | 410 |  |
| `/countries/tuvalu/` | 410 |  |
| `/countries/uganda/` | 410 |  |
| `/countries/ukraine/` | 410 |  |
| `/countries/united-arab-emirates/` | 410 |  |
| `/countries/uruguay/` | 410 |  |
| `/countries/uzbekistan/` | 410 |  |
| `/countries/vanuatu/` | 410 |  |
| `/countries/vietnam/` | 410 |  |
| `/countries/zambia/` | 410 |  |
| `/countries/zimbabwe/` | 410 |  |

## True US equivalent, not in the 239

| Path | Action | Target |
|---|---|---|
| `/countries/united-states/` | 301 | https://everydebtclock.com/ |
