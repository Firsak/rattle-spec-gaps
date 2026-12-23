# Declassification registry

Every call to `expose_secret()` outside its own definition must be listed here,
with the four dimensions from Sabelfeld & Sands: what, who, where, when.
`check_declassify.sh` fails on any call site that is not listed.

| call site | what | to whom | where | when |
|---|---|---|---|---|
| src/lib.rs `View::of` | `internal_note` | tenant admins (`policy::can_see_note`) | building the view | always |
