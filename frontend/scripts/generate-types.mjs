import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const root = resolve(frontend, "..");
const python = process.env.PYTHON || (process.platform === "win32" ? resolve(root, ".venv", "Scripts", "python.exe") : "python");
const schema = JSON.parse(execFileSync(python, ["-c", "import json; from app.main import app; print(json.dumps(app.openapi()))"], {
  cwd: root,
  env: { ...process.env, PYTHONPATH: resolve(root, "backend") },
  encoding: "utf8",
}));

function typeFor(value) {
  if (!value) return "unknown";
  if (value.$ref) return value.$ref.split("/").at(-1);
  if (value.anyOf) return value.anyOf.map(typeFor).join(" | ");
  if (value.allOf) return value.allOf.map(typeFor).join(" & ");
  if (value.enum) return value.enum.map((item) => JSON.stringify(item)).join(" | ");
  if (value.type === "array") return `Array<${typeFor(value.items)}>`;
  if (value.type === "object") {
    if (value.additionalProperties) return `Record<string, ${typeFor(value.additionalProperties)}>`;
    return objectFor(value);
  }
  return { string: "string", integer: "number", number: "number", boolean: "boolean", null: "null" }[value.type] ?? "unknown";
}

function objectFor(value) {
  const required = new Set(value.required ?? []);
  const fields = Object.entries(value.properties ?? {}).map(([name, child]) => `${JSON.stringify(name)}${required.has(name) ? "" : "?"}: ${typeFor(child)};`);
  return fields.length ? `{ ${fields.join(" ")} }` : "Record<string, never>";
}

const models = Object.entries(schema.components?.schemas ?? {})
  .map(([name, value]) => `export type ${name} = ${objectFor(value)};`)
  .join("\n");
const destination = resolve(frontend, "src", "generated", "api.ts");
mkdirSync(dirname(destination), { recursive: true });
writeFileSync(destination, `// Generated from FastAPI OpenAPI. Do not edit by hand.\n${models}\n`);
console.log(`Generated ${Object.keys(schema.components?.schemas ?? {}).length} OpenAPI schema types.`);
