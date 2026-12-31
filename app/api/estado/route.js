import { readFileSync } from "node:fs";
import { join } from "node:path";

export const dynamic = "force-static";

export function GET() {
  try {
    const status = JSON.parse(readFileSync(join(process.cwd(), "datos/incremental/monitoreo/estado.json"), "utf8"));
    return Response.json(status);
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    return Response.json({version: 1, ultima: null, ventana: null});
  }
}
