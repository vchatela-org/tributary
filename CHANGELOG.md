# Changelog

## [0.40.8](https://github.com/vchatela-org/tributary/compare/v0.40.7...v0.40.8) (2026-12-29)


### Dependencies

* bump chainguard/python from `db6cb49` to `5e91a38` ([#222](https://github.com/vchatela-org/tributary/issues/222)) ([a84554b](https://github.com/vchatela-org/tributary/commit/a84554b7fcee9c44d7880d93b7828130a998a8de))
* bump fastapi from 0.168.3 to 0.168.5 ([#226](https://github.com/vchatela-org/tributary/issues/226)) ([d08faa2](https://github.com/vchatela-org/tributary/commit/d08faa2490d6f6b77f5d9ded5e17a086b6f7e73f))

## [0.40.7](https://github.com/vchatela-org/tributary/compare/v0.40.6...v0.40.7) (2026-12-24)


### Bug Fixes

* **connectors:** count same-second GitHub runs right, keep WHOOP bedtimes across a clock change ([#212](https://github.com/vchatela-org/tributary/issues/212)) ([e513396](https://github.com/vchatela-org/tributary/commit/e5133961923c99b9e90d0d67a5f9d08008cab365))
* **dashboards:** add up the same day, and take the nap off the sleep need ([#217](https://github.com/vchatela-org/tributary/issues/217)) ([e2db491](https://github.com/vchatela-org/tributary/commit/e2db491869a4ad831f6a788b536d551dfb5e274d))
* **dashboards:** bound the weekly workouts, show bone as kilograms, offer only the run's feet ([#210](https://github.com/vchatela-org/tributary/issues/210)) ([b9bf5f2](https://github.com/vchatela-org/tributary/commit/b9bf5f290deb20b4fb032b9551aef2321383fe87))
* runs, bedtimes and nights around a clock change, a lie-in or midnight ([#216](https://github.com/vchatela-org/tributary/issues/216)) ([1a2c0d8](https://github.com/vchatela-org/tributary/commit/1a2c0d8b630c528d75df37581e05560e8074c5c9))
* **scheduler:** run each scheduled occurrence once ([#213](https://github.com/vchatela-org/tributary/issues/213)) ([dc9f642](https://github.com/vchatela-org/tributary/commit/dc9f642618d2f9c175c49b5e379a97a1873b0257))
* **scheduler:** survive a database error, delete uploads a restart cut off ([#214](https://github.com/vchatela-org/tributary/issues/214)) ([8ef296d](https://github.com/vchatela-org/tributary/commit/8ef296dfa272935d07707de7e0d069ce86bf409a))
* **whoop-model:** replace a night that was first read cut short ([#215](https://github.com/vchatela-org/tributary/issues/215)) ([13ee91c](https://github.com/vchatela-org/tributary/commit/13ee91c1e13eaf2d197c2392973123346fa51ee4))

## [0.40.6](https://github.com/vchatela-org/tributary/compare/v0.40.5...v0.40.6) (2026-12-22)


### Dependencies

* bump fastapi from 0.168.0 to 0.168.3 ([#206](https://github.com/vchatela-org/tributary/issues/206)) ([6c336d6](https://github.com/vchatela-org/tributary/commit/6c336d6d166d83a623b54ddaffc0e1ca48296774))

## [0.40.5](https://github.com/vchatela-org/tributary/compare/v0.40.4...v0.40.5) (2026-12-22)


### Dependencies

* bump chainguard/python from `7850ae5` to `db6cb49` ([#199](https://github.com/vchatela-org/tributary/issues/199)) ([e585459](https://github.com/vchatela-org/tributary/commit/e58545903f3386680f437d3544d969cb61315023))
* bump python-multipart from 0.0.34 to 0.0.37 ([#207](https://github.com/vchatela-org/tributary/issues/207)) ([a7a489e](https://github.com/vchatela-org/tributary/commit/a7a489e3c920094c9dcef99666e8e261ed37fa6c))
* bump uvicorn from 0.56.0 to 0.58.0 ([#205](https://github.com/vchatela-org/tributary/issues/205)) ([594d799](https://github.com/vchatela-org/tributary/commit/594d7993f61935372a3b1b01fdcb76a1d74769ee))

## [0.40.4](https://github.com/vchatela-org/tributary/compare/v0.40.3...v0.40.4) (2026-12-20)


### Bug Fixes

* **whoop-model:** count a heart-rate strain from the last 3 nights' resting HR ([#197](https://github.com/vchatela-org/tributary/issues/197)) ([072039b](https://github.com/vchatela-org/tributary/commit/072039b66779703f55cd777a5be6461e0ad55fd2))

## [0.40.3](https://github.com/vchatela-org/tributary/compare/v0.40.2...v0.40.3) (2026-12-20)


### Bug Fixes

* **healthspan:** refit four age-impact slopes on eight weeks of the app ([#195](https://github.com/vchatela-org/tributary/issues/195)) ([5083a52](https://github.com/vchatela-org/tributary/commit/5083a521a7fed1d8403c1563215b1e27a2e45a57))

## [0.40.2](https://github.com/vchatela-org/tributary/compare/v0.40.1...v0.40.2) (2026-12-14)


### Dependencies

* bump chainguard/python from `3930eb9` to `7850ae5` ([#189](https://github.com/vchatela-org/tributary/issues/189)) ([6d6cfa6](https://github.com/vchatela-org/tributary/commit/6d6cfa6dc113aef62f2bfd287481fa3827297585))
* bump fastapi from 0.165.2 to 0.168.0 ([#193](https://github.com/vchatela-org/tributary/issues/193)) ([aaadff8](https://github.com/vchatela-org/tributary/commit/aaadff8ef8dfc33e2fdc2583dfc1b3a9ed9a38d0))

## [0.40.1](https://github.com/vchatela-org/tributary/compare/v0.40.0...v0.40.1) (2026-12-10)


### Dependencies

* bump chainguard/python from `f986be5` to `3930eb9` ([#183](https://github.com/vchatela-org/tributary/issues/183)) ([ad15926](https://github.com/vchatela-org/tributary/commit/ad15926d9b678fd89bb9aa62955670859d0f7722))
* bump cryptography from 50.0.2 to 51.0.1 ([#185](https://github.com/vchatela-org/tributary/issues/185)) ([5fb5828](https://github.com/vchatela-org/tributary/commit/5fb5828af0f2ea4164fb26b36734d319b31460a6))
* bump uvicorn from 0.54.0 to 0.56.0 ([#186](https://github.com/vchatela-org/tributary/issues/186)) ([31f4b64](https://github.com/vchatela-org/tributary/commit/31f4b64a9036928dcf37023e2dbc85030b7930e0))

## [0.40.0](https://github.com/vchatela-org/tributary/compare/v0.39.1...v0.40.0) (2026-12-09)


### Features

* draw WHOOP's privacy-export series and use its sleep latency in the WHOOP models ([#180](https://github.com/vchatela-org/tributary/issues/180)) ([cf8bfe6](https://github.com/vchatela-org/tributary/commit/cf8bfe6ed49f745a0612d69b9aca7f72a2bc7543))

## [0.39.1](https://github.com/vchatela-org/tributary/compare/v0.39.0...v0.39.1) (2026-12-08)


### Dependencies

* bump chainguard/python from `1689a3c` to `f986be5` ([#173](https://github.com/vchatela-org/tributary/issues/173)) ([89b728a](https://github.com/vchatela-org/tributary/commit/89b728a5800f6edb17cc0e007f0b8605bd328d94))
* bump fastapi from 0.165.0 to 0.165.2 ([#177](https://github.com/vchatela-org/tributary/issues/177)) ([5b14308](https://github.com/vchatela-org/tributary/commit/5b143082d1ff9f9a02330cc9f5c2411704ad2b4d))
* bump pydantic-settings from 2.16.3 to 2.16.4 ([#174](https://github.com/vchatela-org/tributary/issues/174)) ([073b526](https://github.com/vchatela-org/tributary/commit/073b5260cc99acddb15ebf551778d4c00e2f15f7))
* bump renpho-api from 0.5.0 to 0.5.1 ([#175](https://github.com/vchatela-org/tributary/issues/175)) ([16ff2ca](https://github.com/vchatela-org/tributary/commit/16ff2ca316898c763892312623f23b2bf2d38743))
* bump sqlalchemy from 2.1.9 to 2.1.10 ([#178](https://github.com/vchatela-org/tributary/issues/178)) ([776f895](https://github.com/vchatela-org/tributary/commit/776f895c4cb19baf730766fe1c9e8f4393302b1c))

## [0.39.0](https://github.com/vchatela-org/tributary/compare/v0.38.1...v0.39.0) (2026-12-01)


### Features

* **whoop:** import WHOOP's privacy export ([#171](https://github.com/vchatela-org/tributary/issues/171)) ([1ccc590](https://github.com/vchatela-org/tributary/commit/1ccc59036496e48f3004048600bf8a511fd3c0c3))

## [0.38.1](https://github.com/vchatela-org/tributary/compare/v0.38.0...v0.38.1) (2026-12-01)


### Bug Fixes

* **tests:** anchor the import checklist test to the current local month ([#169](https://github.com/vchatela-org/tributary/issues/169)) ([15790e4](https://github.com/vchatela-org/tributary/commit/15790e47ec6f9570793546db1d2f937c3e880da6))


### Dependencies

* bump chainguard/python from `e2736ac` to `1689a3c` ([#161](https://github.com/vchatela-org/tributary/issues/161)) ([0275de9](https://github.com/vchatela-org/tributary/commit/0275de92d29e81399f14f206f63f357b132dcc81))
* bump cronsim from 2.8 to 2.9 ([#165](https://github.com/vchatela-org/tributary/issues/165)) ([653722f](https://github.com/vchatela-org/tributary/commit/653722f44bfd8dc004ec2ca76c63a68e2c8d2d93))

## [0.38.0](https://github.com/vchatela-org/tributary/compare/v0.37.1...v0.38.0) (2026-11-30)


### Features

* **todoist:** write a subtask's parent path for the weekly review ([#167](https://github.com/vchatela-org/tributary/issues/167)) ([12b786f](https://github.com/vchatela-org/tributary/commit/12b786f9371a29caffaaed1344885430863e8557))

## [0.37.1](https://github.com/vchatela-org/tributary/compare/v0.37.0...v0.37.1) (2026-11-23)


### Bug Fixes

* **whoop_model:** weigh the minutes near max HR like WHOOP in the strain from a heart rate ([#158](https://github.com/vchatela-org/tributary/issues/158)) ([5e18454](https://github.com/vchatela-org/tributary/commit/5e184542dde220b452e27338fbe63382afcf085c))

## [0.37.0](https://github.com/vchatela-org/tributary/compare/v0.36.2...v0.37.0) (2026-11-23)


### Features

* **influxdb:** send HTTP basic auth when configured ([#156](https://github.com/vchatela-org/tributary/issues/156)) ([a56fcee](https://github.com/vchatela-org/tributary/commit/a56fcee2510d3a2c56a8a35388398406b2e35322))

## [0.36.2](https://github.com/vchatela-org/tributary/compare/v0.36.1...v0.36.2) (2026-11-23)


### Bug Fixes

* **tests:** make the WHOOP model test independent of the run time ([#154](https://github.com/vchatela-org/tributary/issues/154)) ([4631038](https://github.com/vchatela-org/tributary/commit/463103828213cd2dd0930076fec25adaec7488ab))

## [0.36.1](https://github.com/vchatela-org/tributary/compare/v0.36.0...v0.36.1) (2026-11-23)


### Dependencies

* bump chainguard/python from `2ba88df` to `e2736ac` ([#147](https://github.com/vchatela-org/tributary/issues/147)) ([1070908](https://github.com/vchatela-org/tributary/commit/107090817dce1d452e035562771f16858e2b6d96))
* bump fastapi from 0.162.7 to 0.165.0 ([#152](https://github.com/vchatela-org/tributary/issues/152)) ([70f6d49](https://github.com/vchatela-org/tributary/commit/70f6d499df3e1bd0cd1ae05dbe5d186ebe0da845))
* bump pydantic from 2.14.3 to 2.14.4 ([#149](https://github.com/vchatela-org/tributary/issues/149)) ([32050cc](https://github.com/vchatela-org/tributary/commit/32050cc9285a9ce9a0dffda62bdccc0f01fa2fc2))
* bump python-multipart from 0.0.33 to 0.0.34 ([#151](https://github.com/vchatela-org/tributary/issues/151)) ([c2dd784](https://github.com/vchatela-org/tributary/commit/c2dd784d205ec9098c9841bf88a3a8cffdc4baa8))
* bump renpho-api from 0.2.0 to 0.5.0 ([#148](https://github.com/vchatela-org/tributary/issues/148)) ([3351bcd](https://github.com/vchatela-org/tributary/commit/3351bcdc5dcb5830e11a32bc36904483e1dd8df1))
* bump sqlalchemy from 2.1.8 to 2.1.9 ([#150](https://github.com/vchatela-org/tributary/issues/150)) ([c254059](https://github.com/vchatela-org/tributary/commit/c2540599e25d895e403d6ad92170ef5ea176472c))

## [0.36.0](https://github.com/vchatela-org/tributary/compare/v0.35.0...v0.36.0) (2026-11-21)


### Features

* **refresh:** refresh hooks and a "Refresh now" chain for the WHOOP models ([#145](https://github.com/vchatela-org/tributary/issues/145)) ([16f9f27](https://github.com/vchatela-org/tributary/commit/16f9f2795f0ca52f44adf34ca010958b3297a267))

## [0.35.0](https://github.com/vchatela-org/tributary/compare/v0.34.0...v0.35.0) (2026-11-20)


### Features

* **sleep-planner:** goal picker, clock bedtimes, share of need for a bedtime, data freshness ([5022b40](https://github.com/vchatela-org/tributary/commit/5022b40bf0e72593995ca4be9ccd6c83d2f929cb))
* **sleep-planner:** goal picker, clock bedtimes, share of need for a bedtime, data freshness ([#143](https://github.com/vchatela-org/tributary/issues/143)) ([6f919db](https://github.com/vchatela-org/tributary/commit/6f919db87d44908501c30f743d0631f20fc741e5))

## [0.34.0](https://github.com/vchatela-org/tributary/compare/v0.33.0...v0.34.0) (2026-11-20)


### Features

* **whoop_model:** WHOOP's sleep planner and scores rebuilt from any device ([9daafca](https://github.com/vchatela-org/tributary/commit/9daafca479c8701ea91e48f33ca95962d8a6b32e))
* **whoop_model:** WHOOP's sleep planner and scores rebuilt from any device ([#141](https://github.com/vchatela-org/tributary/issues/141)) ([517cc30](https://github.com/vchatela-org/tributary/commit/517cc30776f8e79ada12f53f360d2e01818521ea))

## [0.33.0](https://github.com/vchatela-org/tributary/compare/v0.32.1...v0.33.0) (2026-11-17)


### Features

* **imports:** allow marking a source with no data ([#138](https://github.com/vchatela-org/tributary/issues/138)) ([91d45eb](https://github.com/vchatela-org/tributary/commit/91d45ebbb6b192ef3674de997f5b570977e11bba))

## [0.32.1](https://github.com/vchatela-org/tributary/compare/v0.32.0...v0.32.1) (2026-11-17)


### Dependencies

* bump chainguard/python from `6b7c43c` to `2ba88df` ([#128](https://github.com/vchatela-org/tributary/issues/128)) ([d4bfe31](https://github.com/vchatela-org/tributary/commit/d4bfe316d8e36c48023b33f4242b77928a5f4100))
* bump fastapi from 0.162.0 to 0.162.7 ([#131](https://github.com/vchatela-org/tributary/issues/131)) ([74e105f](https://github.com/vchatela-org/tributary/commit/74e105f6d7c1ec3170b6c3d91094784bee0816bd))
* bump pydantic-settings from 2.16.2 to 2.16.3 ([#133](https://github.com/vchatela-org/tributary/issues/133)) ([97e83ce](https://github.com/vchatela-org/tributary/commit/97e83ce6cd8c65945e1c32eb950c53abbf4a94f2))

## [0.32.0](https://github.com/vchatela-org/tributary/compare/v0.31.0...v0.32.0) (2026-11-16)


### Features

* **dashboards:** week heatmaps and session lengths on the Phone dashboard ([407e287](https://github.com/vchatela-org/tributary/commit/407e28773e95f3ee788d9afcf80c5f880e5d5afd))
* **dashboards:** week heatmaps and session lengths on the Phone dashboard ([#126](https://github.com/vchatela-org/tributary/issues/126)) ([e478e68](https://github.com/vchatela-org/tributary/commit/e478e687a9d5289d2a6b24218784919920b3eb96))
* **import:** count the points a check changes, not just new ones ([f2aa194](https://github.com/vchatela-org/tributary/commit/f2aa1943ae78f26c3d5c18f0942d83009982a1cd))
* **import:** count the points a check changes, not just new ones ([#136](https://github.com/vchatela-org/tributary/issues/136)) ([9d9d511](https://github.com/vchatela-org/tributary/commit/9d9d51162447fbf749ef1a9a836352b27bdb0069))
* **import:** report how many points a file check would add ([27619ae](https://github.com/vchatela-org/tributary/commit/27619aed47098ca477d8b1196dd74cccfbeee641))
* **import:** report how many points a file check would add ([#135](https://github.com/vchatela-org/tributary/issues/135)) ([b0eb31f](https://github.com/vchatela-org/tributary/commit/b0eb31fddc26875cf7737c8efa8023b22f7f675f))
* **ui:** add monthly import checklist ([dd955d2](https://github.com/vchatela-org/tributary/commit/dd955d2e4563f9c44909daefabf2140e0e61a0bb))
* **ui:** add monthly import checklist ([#137](https://github.com/vchatela-org/tributary/issues/137)) ([475b255](https://github.com/vchatela-org/tributary/commit/475b25565c4354f386721ab40ca24192f3a36b18))

## [0.31.0](https://github.com/vchatela-org/tributary/compare/v0.30.0...v0.31.0) (2026-11-10)


### Features

* **dashboards:** filter apps out of the Phone dashboard ([b3295ff](https://github.com/vchatela-org/tributary/commit/b3295ff71c4a9d9659ca8a5965157e4d64f88c2b))
* **dashboards:** filter apps out of the Phone dashboard ([#124](https://github.com/vchatela-org/tributary/issues/124)) ([8f6d2c3](https://github.com/vchatela-org/tributary/commit/8f6d2c38e064019c251808f26e819dfbf18e8719))

## [0.30.0](https://github.com/vchatela-org/tributary/compare/v0.29.1...v0.30.0) (2026-11-10)


### Features

* **app_usage:** categorise apps by kind of use (Google Play opt-in), and a Phone dashboard ([#123](https://github.com/vchatela-org/tributary/issues/123)) ([fea26bf](https://github.com/vchatela-org/tributary/commit/fea26bf6bde0a070713ea07421b72c9d321c9a09))
* **app_usage:** categorise apps by kind of use, and a Phone dashboard ([5822a51](https://github.com/vchatela-org/tributary/commit/5822a514914c55756e7a58fc96b37c0bc40fbbf7))
* **app_usage:** import the phone's screen time from App Usage backups ([6451854](https://github.com/vchatela-org/tributary/commit/64518547f3ab4e2997450989f2beaf143e5c7d6f))
* **app_usage:** import the phone's screen time from App Usage backups ([#121](https://github.com/vchatela-org/tributary/issues/121)) ([1d9fc07](https://github.com/vchatela-org/tributary/commit/1d9fc070a6282ed4e51cc1a29bab88b4996954b6))
* **app_usage:** read an app's category from Google Play (opt-in) ([a6355b1](https://github.com/vchatela-org/tributary/commit/a6355b10008e4e18b8605cad8e9f366d08f2d5cf))

## [0.29.1](https://github.com/vchatela-org/tributary/compare/v0.29.0...v0.29.1) (2026-11-10)


### Bug Fixes

* restore main's pydantic and cronsim pins in the merge resolution ([6ee70a0](https://github.com/vchatela-org/tributary/commit/6ee70a01dc0295a085f11edaf1806550a3192b39))


### Dependencies

* bump chainguard/python from `29ab100` to `6b7c43c` ([14a3f33](https://github.com/vchatela-org/tributary/commit/14a3f3364284ec88f8a963755d77fa7b8163666b))
* bump chainguard/python from `29ab100` to `6b7c43c` ([#114](https://github.com/vchatela-org/tributary/issues/114)) ([3d0f813](https://github.com/vchatela-org/tributary/commit/3d0f8133c02b35c714985f29f4f55fb1000f24bb))
* bump cronsim from 2.7 to 2.8 ([1a46bc9](https://github.com/vchatela-org/tributary/commit/1a46bc98cb0a767797c69389b026b73ec40d8cc2))
* bump cronsim from 2.7 to 2.8 ([#117](https://github.com/vchatela-org/tributary/issues/117)) ([c6f7988](https://github.com/vchatela-org/tributary/commit/c6f7988b0cdfffa339b6bc2344345715f0fc5292))
* bump pydantic from 2.14.2 to 2.14.3 ([3af9812](https://github.com/vchatela-org/tributary/commit/3af98123a74487832bfc34305ab33395e88281be))
* bump pydantic from 2.14.2 to 2.14.3 ([#118](https://github.com/vchatela-org/tributary/issues/118)) ([cef2326](https://github.com/vchatela-org/tributary/commit/cef2326638ecfe987a801088807f01aeeb48d254))
* bump python-multipart from 0.0.32 to 0.0.33 ([0bcedd2](https://github.com/vchatela-org/tributary/commit/0bcedd245c9676c2551d5ea3a6f4a1818d5b7a80))
* bump python-multipart from 0.0.32 to 0.0.33 ([#115](https://github.com/vchatela-org/tributary/issues/115)) ([c7389ea](https://github.com/vchatela-org/tributary/commit/c7389eab78845dfe1318d9d1bc53898d67c0e44e))
* bump sqlalchemy from 2.1.6 to 2.1.8 ([9fbad43](https://github.com/vchatela-org/tributary/commit/9fbad43b7cf1845d659909f58ea5b67f5ca10742))
* bump sqlalchemy from 2.1.6 to 2.1.8 ([#119](https://github.com/vchatela-org/tributary/issues/119)) ([88d6218](https://github.com/vchatela-org/tributary/commit/88d6218cf3e205bd260cebdb70dd66971ec169a3))

## [0.29.0](https://github.com/vchatela-org/tributary/compare/v0.28.0...v0.29.0) (2026-11-05)


### Features

* **stryd:** draw any stretch of a run's footpath, km by km and in 3D ([a310469](https://github.com/vchatela-org/tributary/commit/a3104697e43be276e90cc5ee7fc3fdb1117d57c2))
* **stryd:** draw any stretch of a run's footpath, km by km and in 3D ([#112](https://github.com/vchatela-org/tributary/issues/112)) ([440d671](https://github.com/vchatela-org/tributary/commit/440d67177561d0566a507b12b32e497b27d85057))

## [0.28.0](https://github.com/vchatela-org/tributary/compare/v0.27.1...v0.28.0) (2026-11-05)


### Features

* **stryd:** import a Stryd Duo's Footpath and draw it in Grafana ([7cb4bd7](https://github.com/vchatela-org/tributary/commit/7cb4bd7c1a28a0c469a5025da2ec8b23ce0e6d80))
* **stryd:** import a Stryd Duo's Footpath and draw it in Grafana ([#110](https://github.com/vchatela-org/tributary/issues/110)) ([3363f39](https://github.com/vchatela-org/tributary/commit/3363f39530b4ef9219b7e19e278e27af720fe20d))

## [0.27.1](https://github.com/vchatela-org/tributary/compare/v0.27.0...v0.27.1) (2026-11-05)


### Bug Fixes

* **docker:** rebase on Chainguard python with expat 2.10.0 ([#108](https://github.com/vchatela-org/tributary/issues/108)) ([c29dcd3](https://github.com/vchatela-org/tributary/commit/c29dcd3ebbddcfee3ed084be4a723b097b0c71d8))

## [0.27.0](https://github.com/vchatela-org/tributary/compare/v0.26.2...v0.27.0) (2026-11-05)


### Features

* **grafana:** Running shows a Stryd footpod's power and form ([#106](https://github.com/vchatela-org/tributary/issues/106)) ([cc54c6c](https://github.com/vchatela-org/tributary/commit/cc54c6c16326a52da5bbedbc10fc48254151258c))

## [0.26.2](https://github.com/vchatela-org/tributary/compare/v0.26.1...v0.26.2) (2026-11-03)


### Bug Fixes

* **grafana:** Running reads a lap by its activity's type, not the lap's sport ([#104](https://github.com/vchatela-org/tributary/issues/104)) ([0594a24](https://github.com/vchatela-org/tributary/commit/0594a246f039a6256727409d3931c45070077195))

## [0.26.1](https://github.com/vchatela-org/tributary/compare/v0.26.0...v0.26.1) (2026-11-02)


### Bug Fixes

* **mytherapy:** import as-needed doses with no scheduled time ([#102](https://github.com/vchatela-org/tributary/issues/102)) ([7b0e668](https://github.com/vchatela-org/tributary/commit/7b0e6689b633b55bfcaf6c7fd9823da7b3e67a56))

## [0.26.0](https://github.com/vchatela-org/tributary/compare/v0.25.1...v0.26.0) (2026-11-02)


### Features

* **grafana:** a Running dashboard, every 10 km compared on its best 10 km ([1d8a7db](https://github.com/vchatela-org/tributary/commit/1d8a7db1303177a4afa5c303e3541ce7758f43aa))
* **grafana:** a Running dashboard, every 10 km compared on its best 10 km ([#100](https://github.com/vchatela-org/tributary/issues/100)) ([efa7865](https://github.com/vchatela-org/tributary/commit/efa7865ca3f32de3d89d89097492dcb6eda8fc7d))

## [0.25.1](https://github.com/vchatela-org/tributary/compare/v0.25.0...v0.25.1) (2026-11-02)


### Dependencies

* bump chainguard/python from `e86043e` to `8a57809` ([05f5854](https://github.com/vchatela-org/tributary/commit/05f5854768391667a6e8440f5ece82c8d9d11b30))
* bump chainguard/python from `e86043e` to `8a57809` ([#94](https://github.com/vchatela-org/tributary/issues/94)) ([53fff9d](https://github.com/vchatela-org/tributary/commit/53fff9dee63de4bf8f597c4a176ada2c013fa7b3))
* bump pydantic from 2.14.1 to 2.14.2 ([88be160](https://github.com/vchatela-org/tributary/commit/88be1604e353dab7ffc390cf3b3cedeb42741e02))
* bump pydantic from 2.14.1 to 2.14.2 ([#98](https://github.com/vchatela-org/tributary/issues/98)) ([6e6bb82](https://github.com/vchatela-org/tributary/commit/6e6bb82f521b530bbbf3d6dbb857a77f9d619c73))
* bump pydantic-settings from 2.16.1 to 2.16.2 ([cb3d6b8](https://github.com/vchatela-org/tributary/commit/cb3d6b825ae2325b4448d03670f7d0cef29992a5))
* bump pydantic-settings from 2.16.1 to 2.16.2 ([#97](https://github.com/vchatela-org/tributary/issues/97)) ([326dcce](https://github.com/vchatela-org/tributary/commit/326dccee338dac9203df82aee3b6e79c951ff1ec))
* bump tzdata from 2026.5 to 2026.6 ([437f2b8](https://github.com/vchatela-org/tributary/commit/437f2b8476c6ec423efc2d3d412dedd8f92f1478))
* bump tzdata from 2026.5 to 2026.6 ([#96](https://github.com/vchatela-org/tributary/issues/96)) ([f794137](https://github.com/vchatela-org/tributary/commit/f794137d2cfb18015126dab9be276e226ec30492))

## [0.25.0](https://github.com/vchatela-org/tributary/compare/v0.24.2...v0.25.0) (2026-10-29)


### Features

* **grafana:** read Fitbit's series in the Sleep, Activity and Healthspan dashboards ([325f69d](https://github.com/vchatela-org/tributary/commit/325f69dc831b5b825900c714ccfd5aec213b8dc3))
* **grafana:** read Fitbit's series in the Sleep, Activity and Healthspan dashboards ([#91](https://github.com/vchatela-org/tributary/issues/91)) ([6b75cdc](https://github.com/vchatela-org/tributary/commit/6b75cdc53412d91a3441bc931c76c9fec14c500d))


### Dependencies

* bump chainguard/python from `396cfa5` to `e86043e` ([a5d2b03](https://github.com/vchatela-org/tributary/commit/a5d2b039c42f611c39b8bab135c38225fb03704e))
* bump chainguard/python from `396cfa5` to `e86043e` ([#87](https://github.com/vchatela-org/tributary/issues/87)) ([950444e](https://github.com/vchatela-org/tributary/commit/950444ee5da45777089b1224d1e1b75ce87fda54))
* bump fastapi from 0.156.8 to 0.162.0 ([bc6e418](https://github.com/vchatela-org/tributary/commit/bc6e418316adc685f228705cb2efd73fa30be769))
* bump fastapi from 0.156.8 to 0.162.0 ([#88](https://github.com/vchatela-org/tributary/issues/88)) ([cb36f83](https://github.com/vchatela-org/tributary/commit/cb36f83c3d0677418e00a17b145c04017d253aba))
* bump sqlalchemy from 2.1.5 to 2.1.6 ([c35214f](https://github.com/vchatela-org/tributary/commit/c35214f0f83d10f094faf87f08a959fdaff7b3c3))
* bump sqlalchemy from 2.1.5 to 2.1.6 ([#89](https://github.com/vchatela-org/tributary/issues/89)) ([a14c874](https://github.com/vchatela-org/tributary/commit/a14c8744f7d6c67515a10d3eda91bc730e19b41c))

## [0.24.2](https://github.com/vchatela-org/tributary/compare/v0.24.1...v0.24.2) (2026-10-23)


### Dependencies

* bump chainguard/python from `6611f09` to `396cfa5` ([f5a3693](https://github.com/vchatela-org/tributary/commit/f5a36938eef9fc9558a2ce22059d8ab377fef3fa))
* bump chainguard/python from `6611f09` to `396cfa5` ([#81](https://github.com/vchatela-org/tributary/issues/81)) ([d4d738d](https://github.com/vchatela-org/tributary/commit/d4d738ddb22c38633fb172a21f0e5d631642533b))
* bump fastapi from 0.143.2 to 0.156.8 ([d1984a4](https://github.com/vchatela-org/tributary/commit/d1984a48eda6c87c4905fd54f96f6bd9ce790cc8))
* bump fastapi from 0.143.2 to 0.156.8 ([#82](https://github.com/vchatela-org/tributary/issues/82)) ([d02a3f2](https://github.com/vchatela-org/tributary/commit/d02a3f2d66a60ad135a4a428ed5a7afae82d19b2))
* bump pydantic-settings from 2.16.0 to 2.16.1 ([e974fcb](https://github.com/vchatela-org/tributary/commit/e974fcb431fd44cb48400af229610848cbdda5bb))
* bump pydantic-settings from 2.16.0 to 2.16.1 ([#85](https://github.com/vchatela-org/tributary/issues/85)) ([3500e5c](https://github.com/vchatela-org/tributary/commit/3500e5c3bc6422a295879b6ed19cea96826f749c))
* bump sqlalchemy from 2.1.4 to 2.1.5 ([113c6b8](https://github.com/vchatela-org/tributary/commit/113c6b846a731909ee592266cc2400c911821972))
* bump sqlalchemy from 2.1.4 to 2.1.5 ([#83](https://github.com/vchatela-org/tributary/issues/83)) ([8419f70](https://github.com/vchatela-org/tributary/commit/8419f709aac9af50216b366a7ef4acedc73b1fef))

## [0.24.1](https://github.com/vchatela-org/tributary/compare/v0.24.0...v0.24.1) (2026-10-21)


### Bug Fixes

* **docker:** take the Chainguard base with the patched CA bundle ([#78](https://github.com/vchatela-org/tributary/issues/78)) ([e85477c](https://github.com/vchatela-org/tributary/commit/e85477cc6b27124545e73c2668ceba6f4940409c))

## [0.24.0](https://github.com/vchatela-org/tributary/compare/v0.23.0...v0.24.0) (2026-10-21)


### Features

* **ui:** show how fresh fitbit-grafana's data is ([#75](https://github.com/vchatela-org/tributary/issues/75)) ([628d8d1](https://github.com/vchatela-org/tributary/commit/628d8d16e25ca2c260c60ecf1f20dff691351044))


### Bug Fixes

* **renpho:** log in with the app identity Renpho accepts ([#77](https://github.com/vchatela-org/tributary/issues/77)) ([74985e1](https://github.com/vchatela-org/tributary/commit/74985e1f819fadebeb03bbbeeb7cd0c6bc64b26a))

## [0.23.0](https://github.com/vchatela-org/tributary/compare/v0.22.0...v0.23.0) (2026-10-19)


### Features

* **github:** tell the runs that used GitHub's hosted runners ([#72](https://github.com/vchatela-org/tributary/issues/72)) ([4246ac4](https://github.com/vchatela-org/tributary/commit/4246ac401ad7dbd2a92daf25398d78c1e23b0fdb))


### Bug Fixes

* **whoop:** leave out an export answer that names no cycle, and say so ([#74](https://github.com/vchatela-org/tributary/issues/74)) ([a404e29](https://github.com/vchatela-org/tributary/commit/a404e29beb93439d01e93c7ae0cdd39f9767f474))

## [0.22.0](https://github.com/vchatela-org/tributary/compare/v0.21.0...v0.22.0) (2026-10-19)


### Features

* **github:** read the workflow runs, their durations and outcomes ([#69](https://github.com/vchatela-org/tributary/issues/69)) ([e2fc937](https://github.com/vchatela-org/tributary/commit/e2fc937fbb995d321d023b52843422ec55249778))

## [0.21.0](https://github.com/vchatela-org/tributary/compare/v0.20.0...v0.21.0) (2026-10-19)


### Features

* **ui:** link to Grafana's dashboards from the sidebar ([#67](https://github.com/vchatela-org/tributary/issues/67)) ([bf51199](https://github.com/vchatela-org/tributary/commit/bf51199aa9e18fc49ace1f9857b33480987de7e1))

## [0.20.0](https://github.com/vchatela-org/tributary/compare/v0.19.1...v0.20.0) (2026-10-19)


### Features

* **grafana:** Habits & recovery reads the night after an answer from any journal and the picked sources ([#66](https://github.com/vchatela-org/tributary/issues/66)) ([455058d](https://github.com/vchatela-org/tributary/commit/455058d062366f2c1ed0609cc7401e6dd1c5459a))


### Bug Fixes

* **whoop:** a journal answer lands on the day it is about, whatever the bedtime ([#65](https://github.com/vchatela-org/tributary/issues/65)) ([01dc463](https://github.com/vchatela-org/tributary/commit/01dc463f54d8527741c59b0ed67b937e46824539))

## [0.19.1](https://github.com/vchatela-org/tributary/compare/v0.19.0...v0.19.1) (2026-10-19)


### Dependencies

* Bump pydantic from 2.14.0 to 2.14.1
* Bump pydantic-settings from 2.15.0 to 2.16.0
* Bump fastapi from 0.143.0 to 0.143.2
* Bump chainguard/python from `e8e6a6f` to `905b317`
* Bump grafana/grafana from 13.2.3 to 13.2.4

### CI

* Bump the shared `pr-title` and `release-please` workflows to 1.3.1

## [0.19.0](https://github.com/vchatela-org/tributary/compare/v0.18.0...v0.19.0) (2026-10-15)


### Features

* **grafana:** Healthspan prints each bar's scale underneath, as the app does ([#54](https://github.com/vchatela-org/tributary/issues/54)) ([618049b](https://github.com/vchatela-org/tributary/commit/618049b33bc04afcc41c3c5a1281d432ccd54294))

## [0.18.0](https://github.com/vchatela-org/tributary/compare/v0.17.0...v0.18.0) (2026-10-15)


### Features

* **grafana:** Healthspan on WHOOP's model, for any source ([#52](https://github.com/vchatela-org/tributary/issues/52)) ([c6ae3cb](https://github.com/vchatela-org/tributary/commit/c6ae3cb6482faf6ee7996f5f7f5c1ab8207863ef))

## [0.17.0](https://github.com/vchatela-org/tributary/compare/v0.16.0...v0.17.0) (2026-10-15)


### Features

* **grafana:** Healthspan's tiles turn yellow below a published guideline ([#50](https://github.com/vchatela-org/tributary/issues/50)) ([796cf78](https://github.com/vchatela-org/tributary/commit/796cf78e7a25013ea4ed50b6afde5c325794795c))

## [0.16.0](https://github.com/vchatela-org/tributary/compare/v0.15.0...v0.16.0) (2026-10-15)


### Features

* **grafana:** merge the homelab dashboards into Tributary's, and fix what they had found ([#48](https://github.com/vchatela-org/tributary/issues/48)) ([b017988](https://github.com/vchatela-org/tributary/commit/b01798869222781c547696ea6cdfbcc7cefc037b))
* **grafana:** one source picker per value, and the sleep score against the day's tasks ([#47](https://github.com/vchatela-org/tributary/issues/47)) ([c11ad3f](https://github.com/vchatela-org/tributary/commit/c11ad3f776d29fb3eb6b2f8e195686846d646a29))

## [0.15.0](https://github.com/vchatela-org/tributary/compare/v0.14.0...v0.15.0) (2026-10-15)


### Features

* **github:** a GitHub connector: who wrote the commits, hosted minutes against the included ones ([#45](https://github.com/vchatela-org/tributary/issues/45)) ([46d0f5d](https://github.com/vchatela-org/tributary/commit/46d0f5dab7ad36903e1c9f97ffa2c780540754e3))

## [0.14.0](https://github.com/vchatela-org/tributary/compare/v0.13.0...v0.14.0) (2026-10-14)


### Features

* **whoop:** carry the night's sleep and the day's strain on each journal answer ([#43](https://github.com/vchatela-org/tributary/issues/43)) ([20e0ee2](https://github.com/vchatela-org/tributary/commit/20e0ee2e212e68b8dad67b2a454136adbba64c29))

## [0.13.0](https://github.com/vchatela-org/tributary/compare/v0.12.0...v0.13.0) (2026-10-14)


### Features

* **whoop:** a sport tag on workouts, and the cycle's recovery on each journal answer ([#41](https://github.com/vchatela-org/tributary/issues/41)) ([7ba1405](https://github.com/vchatela-org/tributary/commit/7ba14054a486d9af6e89bd59665078c7dd159793))

## [0.12.0](https://github.com/vchatela-org/tributary/compare/v0.11.0...v0.12.0) (2026-10-14)


### Features

* **sleep-as-android:** a Sleep as Android backup connector ([#39](https://github.com/vchatela-org/tributary/issues/39)) ([5b402c2](https://github.com/vchatela-org/tributary/commit/5b402c217108b196971d624321c424a537e152f6))

## [0.11.0](https://github.com/vchatela-org/tributary/compare/v0.10.1...v0.11.0) (2026-10-14)


### Features

* **grafana:** Healthspan, Sleep, Activity & fitness and Correlations dashboards, one series and one colour per source ([#33](https://github.com/vchatela-org/tributary/issues/33)) ([0453f02](https://github.com/vchatela-org/tributary/commit/0453f02e5b0c6c6d7cb136ae4d3676cb77e185b1))
* **ui:** show how fresh garmin-grafana's data is ([#32](https://github.com/vchatela-org/tributary/issues/32)) ([38a2f20](https://github.com/vchatela-org/tributary/commit/38a2f209cd645dff9e3e8e8d7622216e2202e0fb))
* **whoop:** sleep, recovery, cycles, workouts and journal from WHOOP, built on kryoseu's Whoops ([#35](https://github.com/vchatela-org/tributary/issues/35)) ([1ff75a1](https://github.com/vchatela-org/tributary/commit/1ff75a1e6e34eed9e2769c276f6299a9cca13aa1))

## [0.10.1](https://github.com/vchatela-org/tributary/compare/v0.10.0...v0.10.1) (2026-10-14)


### Bug Fixes

* clear the CodeQL findings -- pinned actions, a least-privilege Harbor workflow, the back-redirect guard ([#27](https://github.com/vchatela-org/tributary/issues/27)) ([7d4f9f8](https://github.com/vchatela-org/tributary/commit/7d4f9f8bade948741c3bf9dabca5710b78679ce7))
* **web:** build the schedule editor's fallback redirect from the registered connector ([#30](https://github.com/vchatela-org/tributary/issues/30)) ([4762eee](https://github.com/vchatela-org/tributary/commit/4762eee0fda65debb72432f11ed1e96b60402c5d))

## [0.10.0](https://github.com/vchatela-org/tributary/compare/v0.9.0...v0.10.0) (2026-10-13)


### Features

* **grafana:** body composition, medication, nutrition & exercise and Todoist dashboards ([#25](https://github.com/vchatela-org/tributary/issues/25)) ([c406f21](https://github.com/vchatela-org/tributary/commit/c406f21317216c31f417ce01faa6b8d7f20c16ef))

## [0.9.0](https://github.com/vchatela-org/tributary/compare/v0.8.1...v0.9.0) (2026-10-13)


### Features

* **image:** a minimal non-root base, Chainguard Python 3.15 with no shell or package manager ([#23](https://github.com/vchatela-org/tributary/issues/23)) ([965846c](https://github.com/vchatela-org/tributary/commit/965846c55bcf59128fee01cfd91286c2f3798604))

## [0.8.1](https://github.com/vchatela-org/tributary/compare/v0.8.0...v0.8.1) (2026-10-13)


### Bug Fixes

* **ui:** show a compatible tool's databases as code, not with backticks ([#21](https://github.com/vchatela-org/tributary/issues/21)) ([c664797](https://github.com/vchatela-org/tributary/commit/c664797c3afd7bb9ac9022ef9c753b985664e150))

## [0.8.0](https://github.com/vchatela-org/tributary/compare/v0.7.0...v0.8.0) (2026-10-13)


### Features

* **ui:** a friendlier overview -- folded rows, a hue per category, a sidebar ([#20](https://github.com/vchatela-org/tributary/issues/20)) ([1f33360](https://github.com/vchatela-org/tributary/commit/1f3336041df61861800107f43ba3020211f1e216))


### Bug Fixes

* **medisafe:** say what the file holds when it isn't a doses export ([#17](https://github.com/vchatela-org/tributary/issues/17)) ([eccecbb](https://github.com/vchatela-org/tributary/commit/eccecbb5da2f3fe03dc19cef85a843945977d7e6))

## [0.7.0](https://github.com/vchatela-org/tributary/compare/v0.6.0...v0.7.0) (2026-10-13)


### Features

* **ui:** per-source schedules and a redesigned overview by category ([#16](https://github.com/vchatela-org/tributary/issues/16)) ([5ee6d3c](https://github.com/vchatela-org/tributary/commit/5ee6d3c05d40f6599cd342281f533b0224740b85))


### Bug Fixes

* **medisafe:** import the doses the app reports as deleted ([#14](https://github.com/vchatela-org/tributary/issues/14)) ([0f6ac80](https://github.com/vchatela-org/tributary/commit/0f6ac80ac74a774e4839e33a0ebad076c134cfa3))
