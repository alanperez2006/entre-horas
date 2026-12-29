import archive from "../../../data/spjc.json";

export const dynamic = "force-static";

export function GET() {
  return Response.json(archive);
}
