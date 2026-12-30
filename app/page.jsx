import { getArchive } from "./archive.mjs";
import Atlas from "./Atlas";

export default function Page() {
  return <Atlas archive={getArchive()} />;
}
