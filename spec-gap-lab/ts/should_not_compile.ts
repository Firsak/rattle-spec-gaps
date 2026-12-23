// tsc --strict --noEmit should_not_compile.ts   -> must report exactly 2 errors.
// What the compiler DOES catch (honest code paths).
type DocId = string & { readonly __brand: "DocId" };
type Authorized = { readonly doc: DocId; readonly __brand: "Authorized" };
declare function readBranded(t: Authorized): string;

const raw: string = "a1";
readBranded({ doc: raw });                 // error 1: string is not DocId / missing brand
const id: DocId = raw;                     // error 2: raw string is not a DocId
export {};
