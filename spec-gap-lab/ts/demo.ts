// node demo.ts   (Node >= 22.18 strips types; or: tsc --strict --noEmit demo.ts)
//
// Lesson: TypeScript types are erased at runtime. A branded type is a
// compile-time "contract" with no proof behind it, so a single cast defeats it.
// Counter: make the guarantee exist at runtime too.

// ---------------------------------------------------------------------------
// 1. Branded proof token: compile-time only
// ---------------------------------------------------------------------------
type DocId = string & { readonly __brand: "DocId" };
type Authorized = { readonly doc: DocId; readonly __brand: "Authorized" };

const DOCS: Record<string, { owner: string; body: string }> = {
  a1: { owner: "alice", body: "alice gets 90k" },
  a2: { owner: "bob", body: "bob's notes" },
};

function parseDocId(raw: string): DocId | null {
  return /^[a-z]\d{1,6}$/.test(raw) ? (raw as DocId) : null;
}

function authorizeBranded(user: string, id: DocId): Authorized | null {
  return DOCS[id]?.owner === user ? ({ doc: id } as Authorized) : null;
}

function readBranded(t: Authorized): string {
  return DOCS[t.doc].body;
}

const forged = { doc: "a1" } as any as Authorized; // compiles under --strict
console.log("1. branded token");
console.log("   bob, honest   ->", authorizeBranded("bob", parseDocId("a1")!));
console.log("   bob, forged   ->", readBranded(forged), "  <- cast defeats the brand");

// Counter: an unforgeable runtime capability. #private fields cannot be
// written from outside, and the WeakSet remembers which tokens we issued.
class Token {
  static #issued = new WeakSet<Token>();
  readonly #doc: string;
  private constructor(doc: string) {
    this.#doc = doc;
  }
  static issue(user: string, raw: string): Token | null {
    const id = parseDocId(raw);
    if (!id || DOCS[id]?.owner !== user) return null;
    const t = new Token(id);
    Token.#issued.add(t);
    return t;
  }
  static read(t: Token): string {
    if (!Token.#issued.has(t)) throw new Error("forged token rejected at runtime");
    return DOCS[t.#doc].body;
  }
}
try {
  Token.read({ doc: "a1" } as any as Token);
} catch (e) {
  console.log("   counter       ->", (e as Error).message);
}
console.log("   counter, ok   ->", Token.read(Token.issue("bob", "a2")!));

// ---------------------------------------------------------------------------
// 2. Mass assignment, naive blacklist fix, __proto__ bypass
// ---------------------------------------------------------------------------
type Account = { name: string; isAdmin?: boolean };
const requestBody = '{"name":"bob","__proto__":{"isAdmin":true}}'; // attacker JSON

function patchVulnerable(acc: Account, json: string) {
  return Object.assign(acc, JSON.parse(json));
}
function patchBlacklist(acc: Account, json: string) {
  const body = JSON.parse(json);
  delete body.isAdmin;        // "we strip the dangerous field"
  delete body.role;
  return Object.assign(acc, body);
}
function patchWhitelist(acc: Account, json: string): Account {
  const body: unknown = JSON.parse(json);
  if (typeof body !== "object" || body === null) throw new Error("bad body");
  const name = (body as Record<string, unknown>).name;
  if (typeof name !== "string" || name.length > 64) throw new Error("bad name");
  return { ...acc, name }; // only known fields, built field by field
}

console.log("\n2. mass assignment");
console.log("   direct isAdmin  ->", patchVulnerable({ name: "bob" }, '{"isAdmin":true}').isAdmin);
console.log("   blacklist fix   ->", patchBlacklist({ name: "bob" }, '{"isAdmin":true}').isAdmin);
const viaProto = patchBlacklist({ name: "bob" }, requestBody);
console.log("   bypass __proto__->", viaProto.isAdmin, " own keys:", Object.keys(viaProto),
            " <- inherited via prototype");
console.log("   whitelist       ->", patchWhitelist({ name: "bob" }, requestBody).isAdmin);

// ---------------------------------------------------------------------------
// 3. Excessive data exposure: serializing the model instead of a DTO
// ---------------------------------------------------------------------------
type User = { id: string; email: string; passwordHash: string; mfaSecret?: string };
const u: User = { id: "u1", email: "bob@x.io", passwordHash: "$argon2id$..." };
const later = { ...u, mfaSecret: "JBSWY3DPEHPK3PXP" }; // new field, months later

const sendModelMinus = (x: User) => { const { passwordHash, ...rest } = x; return JSON.stringify(rest); };
const sendDto = (x: User) => JSON.stringify({ id: x.id, email: x.email });

console.log("\n3. excessive data exposure");
console.log("   model minus hash ->", sendModelMinus(later), " <- new secret field leaks");
console.log("   explicit DTO     ->", sendDto(later));
