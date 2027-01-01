import { getArchive } from "../../archive.mjs";
import { liveArchive } from "../../live.mjs";

export const dynamic = "force-dynamic";

export async function GET() {
  const archive = await liveArchive(getArchive());
  return Response.json(archive, { headers: {
    "Cache-Control": "public, max-age=0, must-revalidate",
    "Vercel-CDN-Cache-Control": "public, s-maxage=120, stale-while-revalidate=60",
  } });
}
