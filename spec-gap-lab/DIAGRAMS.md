# Diagrams

Plain-language pictures of every principle here and of how each language
enforces it. GitHub renders the Mermaid blocks automatically.

Legend used everywhere: **green** = safe path, **red** = leak or bypass,
**grey** = outside what can be checked here.

---

## 1. The big picture: one request, three outputs

A request crosses a trust boundary, gets parsed, gets a proof of permission, and
only then sees data, and even then only its own *view*. Everything the server emits
(answer, log line, cache entry) is an output that someone else may read.

```mermaid
flowchart LR
    U["Client<br/>(not trusted)"] -->|raw bytes| P["Edge parser"]
    subgraph SERVER["Server (trusted zone)"]
        P -->|typed request| A["Authorize<br/>against policy"]
        A -->|proof token| V["Build view<br/>what THIS user may see"]
        DB[("Database")] --> V
        V --> R["Respond<br/>uses the view only"]
    end
    P -->|garbage| X["Reject"]
    R --> O1["Answer to user"]
    R --> O2["Log line<br/>read by operator"]
    R --> O3["Cache entry<br/>read by next user"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class P,A,V,R safe
    class X bad
```

---

## 2. Zero trust at the edge: parse, don't validate

Data from the network is wrapped as `Untrusted`. The only way to use it is to
parse it into a type that is correct by construction. A handler never accepts
raw input, so a forgotten check is a compile error, not a bug.

```mermaid
flowchart LR
    RAW["Untrusted text<br/>'a1' OR 1=1"] --> PARSE{"Parser<br/>length, charset, shape"}
    PARSE -->|ok| ID["DocId<br/>can only be made here"]
    PARSE -->|fail| E["Same 'not found'<br/>as any other miss"]
    ID --> H["Handler<br/>accepts DocId only"]
    RAW -.->|"type error: not a DocId"| H
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class ID,H safe
    class E bad
```

Why not `requires`? A `requires` says "the caller proves this". On the network
nobody proves anything, so it would be an unchecked promise.

---

## 3. Least privilege: a proof token for one thing

Permission is a value, not a boolean. `authorize` gives a token for **one
document at one moment**. The store reads the id from inside the token, so a
token for document A cannot open document B.

```mermaid
flowchart TB
    subgraph STRONG["Strong API"]
        S1["authorize(bob, a2)"] --> S2["Token: doc=a2, epoch=7"]
        S2 --> S3["store.read(token)<br/>id comes from the token"]
        S3 --> S4["a2 only"]
    end
    subgraph WEAK["Weak API, common in real code"]
        W1["authorize(bob, a2)"] --> W2["Token: 'bob is allowed'"]
        W2 --> W3["store.read(id=a1, token)<br/>id comes from the request"]
        W3 --> W4["a1 leaks: BOLA"]
    end
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class S4 safe
    class W4 bad
```

---

## 4. The view theorem: what "no leak" actually means

"Bob only gets what he may see" is a claim about **two worlds**. Take two
databases that look identical to Bob and differ only in things he may not see.
If Bob's answers differ, something hidden leaked.

```mermaid
flowchart LR
    W1[("World 1<br/>Alice earns 90k")] --> V1["Bob's view"]
    W2[("World 2<br/>Alice earns 120k")] --> V2["Bob's view"]
    V1 --> EQ{"Views equal?"}
    V2 --> EQ
    EQ -->|yes| ANS{"Bob's answers equal?"}
    ANS -->|yes| OK["No leak"]
    ANS -->|no| LEAK["Leak: the answer depends<br/>on something Bob cannot see"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class OK safe
    class LEAK bad
```

The trick: if `respond` only receives the view and never the database, the answers
cannot differ. One lemma covers every handler.

---

## 5. Where leaks hide even when the answer looks right

Each output and each side effect has its own reader. Checking the answer body
alone misses most of the catalogue.

```mermaid
flowchart TB
    H["Handler"] --> B["Answer body<br/>S01 S02 S03"]
    H --> ST["Status code<br/>S05: 403 vs 404"]
    H --> META["Totals and order<br/>S06 count, S07 sort"]
    H --> LOG["Log line<br/>S08"]
    H --> CACHE["Shared cache<br/>S09"]
    H --> T["Time taken<br/>S12"]
    H --> W["Writes<br/>S04 mass assignment"]
    classDef bad fill:#fde2e2,stroke:#c62828
    classDef out fill:#eeeeee,stroke:#888888
    class B,ST,META,LOG,CACHE,W bad
    class T out
```

---

## 6. Two kinds of mistakes, two kinds of checks

A bug can be in the **code** (the policy is right, the code ignores it) or in the
**policy** (the code follows it faithfully, but it says the wrong thing).
Noninterference is measured against the policy, so it is blind to the second kind.

```mermaid
flowchart LR
    subgraph BUGS["What is wrong"]
        C["Code bug<br/>S01..S17"]
        PB["Policy bug<br/>P1..P4"]
    end
    subgraph CHECKS["What catches it"]
        NI["Noninterference<br/>measured against the policy"]
        TH["Theorems about the policy<br/>'tenants never mix'"]
        IND["Simple independent check<br/>'same tenant only'"]
    end
    C --> NI
    PB -.->|invisible| NI
    PB --> TH
    PB --> IND
    classDef bad fill:#fde2e2,stroke:#c62828
    class PB bad
```

---

## 7. Testing the spec itself: vulnerable twins

To know whether a spec is strong enough, break the code on purpose. If the broken
version still passes, the spec is too weak. This is mutation testing of
specifications.

```mermaid
flowchart LR
    S["Write a spec"] --> T["Make a vulnerable twin<br/>one small realistic bug"]
    T --> RUN{"Does the spec<br/>reject the twin?"}
    RUN -->|yes| K["Twin killed<br/>spec sees this bug"]
    RUN -->|no| SV["Twin survived<br/>spec has a gap"]
    SV --> FIX["Strengthen the spec<br/>or add an independent one"]
    FIX --> RUN
    K --> NEXT["Next twin"]
    NEXT --> T
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class K safe
    class SV bad
```

---

## 8. Declassification: the one door out

Sometimes hidden data must be shown on purpose (an admin reads internal notes).
That must happen in one registered place, with what, who, where and when written
down. A grep in CI finds any other door.

```mermaid
flowchart LR
    SEC["Secret value<br/>no ==, redacted in logs"] --> REG{"Listed in<br/>DECLASSIFY.md?"}
    REG -->|"yes: view, admins only"| OUT["Shown to admins"]
    REG -->|"no: main.rs prints it"| CI["CI fails:<br/>unregistered declassification"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class OUT safe
    class CI bad
```

---

## 9. TOCTOU: permission changes between check and use

Each step is allowed on its own. The sequence leaks.

```mermaid
sequenceDiagram
    participant Bob
    participant Server
    participant Admin
    Bob->>Server: read d1
    Server->>Server: check: Bob may read d1 (yes)
    Admin->>Server: remove Bob, then write new secret
    alt vulnerable: check and read are separate
        Server->>Bob: new secret (LEAK)
    else fixed: token remembers permission version
        Server->>Server: version changed since check
        Server->>Bob: stale token, denied
    end
```

---

## 10. Timing: same result, different time

Both comparisons return the same true/false, so they satisfy the same functional
contract. One stops at the first wrong byte, and the stopwatch tells the attacker
how many bytes were right.

```mermaid
sequenceDiagram
    participant Attacker
    participant Server
    Attacker->>Server: guess "a___"
    Server-->>Attacker: false after 1 byte (fast)
    Attacker->>Server: guess "k___"
    Server-->>Attacker: false after 2 bytes (slower)
    Note over Attacker: slower means the first byte is right
    Attacker->>Server: guess "k7__"
    Server-->>Attacker: false after 3 bytes (slower still)
    Note over Attacker,Server: constant-time compare: always the same duration
```

---

## 11. How each language enforces it

### Python: rules checked while running, gaps found by tests

```mermaid
flowchart LR
    CODE["Python code"] --> RUN["Runs as written<br/>no compile-time guard"]
    RUN --> SPECS["Executable specs<br/>W1..STP, 400 random worlds"]
    SPECS --> M["Mutation matrix<br/>which spec kills which twin"]
    RUN -.->|"any shortcut is possible"| LEAK["Leak until a test finds it"]
    classDef bad fill:#fde2e2,stroke:#c62828
    class LEAK bad
```

### Rust: the compiler refuses unsafe shapes, `unsafe` is the hole

```mermaid
flowchart LR
    CODE["Rust code"] --> TC{"Type checker"}
    TC -->|"forge token, raw input,<br/>secret ==, raw table"| NO["Does not compile"]
    TC -->|ok| BIN["Binary"]
    UNS["unsafe transmute"] -->|"compiles: types are not proofs"| BIN
    FORBID["#![forbid(unsafe_code)]"] -->|blocks| UNS
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class NO,FORBID safe
    class UNS bad
```

### TypeScript: types vanish at runtime

```mermaid
flowchart LR
    TS["TypeScript code"] --> TSC{"tsc --strict"}
    TSC --> JS["JavaScript<br/>all types erased"]
    CAST["value as any as Token"] -->|"tsc accepts"| JS
    JS --> REG{"Runtime registry<br/>WeakSet of issued tokens"}
    REG -->|issued here| OKR["Read allowed"]
    REG -->|forged| REJ["Rejected"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class OKR,REJ safe
    class CAST bad
```

### Go: correctness depends on what runs at the same time

```mermaid
flowchart LR
    G1["Reader goroutine"] --> CH["check permission"]
    CH --> GAP["gap"]
    G2["Admin goroutine"] -->|"revoke + write secret"| GAP
    GAP --> RD["read content"]
    RD --> L["~98% of staged races leak"]
    TOK["Token with permission version,<br/>re-checked inside the read lock"] --> Z["0 leaks"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class Z,TOK safe
    class L bad
```

### C: outside every functional contract

```mermaid
flowchart LR
    F["Functional contract:<br/>result == bytes equal"] --> A["leaky_eq<br/>early exit"]
    F --> B["ct_eq<br/>always full length"]
    A --> TA["Timing recovers the secret"]
    B --> TB["Timing showed nothing in this test<br/>(length still visible)"]
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class TB safe
    class TA bad
```

### Summary: who catches what

```mermaid
flowchart TB
    subgraph COMPILE["Before running"]
        RS["Rust types"]
        TSX["TypeScript types<br/>(erasable)"]
    end
    subgraph RUNTIME["While running"]
        PY["Python specs and NI tests"]
        TSR["TS runtime registry"]
        GO["Go epoch tokens"]
    end
    subgraph OUTSIDE["Outside functional checks"]
        C["C timing"]
    end
    subgraph FUTURE["In a verified language"]
        RA["Rattle theorems<br/>proven for all inputs"]
    end
    COMPILE --> FUTURE
    RUNTIME --> FUTURE
    OUTSIDE -.->|"still out of model"| FUTURE
```

---

## 12. The future: build output with a security passport

```mermaid
flowchart LR
    SRC["Handlers + policy<br/>+ policy theorems"] --> CMP["Verifying compiler"]
    AI["Model writes proofs"] --> CMP
    CMP --> BIN["Binary"]
    CMP --> PASS["Security passport<br/>theorems, axioms,<br/>declassifications, not claimed"]
    PASS --> CI{"New axiom or<br/>declassification?"}
    CI -->|"reviewed"| SHIP["Ship"]
    CI -->|"not reviewed"| STOP["Block the merge"]
    HUMAN["Human reviews policy<br/>and theorems in plain language"] --> SRC
    classDef safe fill:#dff5e1,stroke:#2e7d32
    classDef bad fill:#fde2e2,stroke:#c62828
    class SHIP safe
    class STOP bad
```
