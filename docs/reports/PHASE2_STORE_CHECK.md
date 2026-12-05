# Forecast store completeness

Partitions expected: 483; complete: 483; rows present 271,488,144 / expected 271,488,144.

| dataset     | metric   | model              |   expected |   complete |     rows |   expected_rows |
|:------------|:---------|:-------------------|-----------:|-----------:|---------:|----------------:|
| alibaba2018 | cpu      | arima              |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | chronos_bolt_small |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | dlinear            |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | cpu      | ets                |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | itransformer       |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | cpu      | lgbm_global        |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | lgbm_local         |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | patchtst           |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | cpu      | persistence        |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | ridge              |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | cpu      | snaive             |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | arima              |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | chronos_bolt_small |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | dlinear            |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | mem      | ets                |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | itransformer       |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | mem      | lgbm_global        |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | lgbm_local         |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | patchtst           |          9 |          9 | 20526000 |        20526000 |
| alibaba2018 | mem      | persistence        |          3 |          3 |  6842000 |         6842000 |
| alibaba2018 | mem      | ridge              |          3 |          3 |  6842000 |         6842000 |
| timetrack   | cpu      | arima              |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | chronos_bolt_small |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | dlinear            |         24 |         24 |  2856384 |         2856384 |
| timetrack   | cpu      | ets                |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | itransformer       |         24 |         24 |  2856384 |         2856384 |
| timetrack   | cpu      | lgbm_global        |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | lgbm_local         |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | patchtst           |         24 |         24 |  2856384 |         2856384 |
| timetrack   | cpu      | persistence        |          8 |          8 |   952128 |          952128 |
| timetrack   | cpu      | ridge              |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | arima              |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | chronos_bolt_small |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | dlinear            |         24 |         24 |  2856384 |         2856384 |
| timetrack   | disk     | ets                |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | itransformer       |         24 |         24 |  2856384 |         2856384 |
| timetrack   | disk     | lgbm_global        |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | lgbm_local         |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | patchtst           |         24 |         24 |  2856384 |         2856384 |
| timetrack   | disk     | persistence        |          8 |          8 |   952128 |          952128 |
| timetrack   | disk     | ridge              |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | arima              |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | chronos_bolt_small |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | dlinear            |         24 |         24 |  2856384 |         2856384 |
| timetrack   | mem      | ets                |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | itransformer       |         24 |         24 |  2856384 |         2856384 |
| timetrack   | mem      | lgbm_global        |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | lgbm_local         |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | patchtst           |         24 |         24 |  2856384 |         2856384 |
| timetrack   | mem      | persistence        |          8 |          8 |   952128 |          952128 |
| timetrack   | mem      | ridge              |          8 |          8 |   952128 |          952128 |
