# The proved matrix

Printed by `python3 tools/matrix.py`. `X`: a counterexample refutes the spec, `·`: the twin is proved to meet it.
Each cell is a theorem `ROW-COLUMN` in `src/Matrix.antt`. The verdict is given by `formal/check.sh`.

| | W1 | W2 | W3 | NIw | NI | NIm | NIl | FRESH | MA | NIp | WIT | STP |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **REF** reference | · | · | · | · | · | · | · | · | · | · | · | · |
| **S01** BOLA: tenant, not owner | · | **X** | **X** | **X** | **X** | **X** | · | · | · | · | **X** | · |
| **S02** admin skips the tenant | **X** | **X** | **X** | **X** | **X** | **X** | · | · | · | · | · | · |
| **S03** blacklist projection | · | · | **X** | · | **X** | **X** | · | · | · | · | · | · |
| **S04** mass assignment | · | · | · | · | · | · | · | · | **X** | **X** | · | · |
| **S05** 403 against 404 | · | · | · | · | **X** | **X** | · | · | · | · | · | · |
| **S06** total counts hidden rows | · | · | · | **X** | **X** | **X** | · | · | · | · | · | · |
| **S07** order by a hidden field | · | · | · | · | **X** | **X** | · | · | · | · | · | · |
| **S08** titles in the log | · | · | · | · | · | · | **X** | · | · | · | · | · |
| **S09** cache key: request only | · | · | · | · | · | **X** | · | **X** | · | · | · | · |
| **S17** deny all | · | · | · | · | · | · | · | · | · | · | **X** | · |
| **S21** cache survives writes | · | · | · | · | · | · | · | **X** | · | · | · | · |
| **S22** cache key: user id only | · | · | · | · | · | **X** | · | **X** | · | · | · | · |
| **S23** PATCH copies the note to the title | · | · | · | · | · | · | · | · | · | **X** | · | · |
| **P1** policy: tenants not apart | **X** | · | · | · | · | · | · | · | · | · | · | **X** |
| **P2** policy: share shows the note | · | · | · | · | · | · | · | · | · | · | · | **X** |
| **P3** policy: no permit | · | · | · | · | · | · | · | · | · | · | **X** | **X** |
| **P4** policy: owner rule always true | · | · | · | · | · | · | · | · | · | · | · | **X** |

216 cells: 38 refuted, 178 proved.
