import { getArchive } from "../../archive.mjs";

export const dynamic = "force-static";

export function GET() {
  return Response.json(getArchive());
}
