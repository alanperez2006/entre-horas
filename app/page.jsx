import archive from "../data/spjc.json";
import Atlas from "./Atlas";

export default function Page() {
  return <Atlas archive={archive} />;
}
