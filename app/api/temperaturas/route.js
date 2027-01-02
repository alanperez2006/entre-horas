import { getArchive } from "../../archive.mjs";
import { currentReading, liveArchive } from "../../live.mjs";

export const dynamic = "force-dynamic";

export async function GET() {
  const archive = await liveArchive(getArchive());
  // Evitar que un fallo temporal o un informe aún pendiente se propague por la CDN.
  if (!currentReading(archive, new Date())) {
    return Response.json(archive, { headers: {
      "Cache-Control": "no-store",
      "Vercel-CDN-Cache-Control": "no-store",
    } });
  }
  return Response.json(archive, { headers: {
    "Cache-Control": "public, max-age=0, must-revalidate",
    "Vercel-CDN-Cache-Control": "public, s-maxage=60, must-revalidate",
  } });
}
