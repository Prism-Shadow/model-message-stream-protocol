// The release the site describes, read from the TypeScript package as the site is built, so the home
// page never needs a hand edit. The fold bumps the Python package with it; a build where the two
// disagree stops here rather than show one of them.
import packageInfo from "../../../src_ts/package.json";
import pyproject from "../../../src_py/pyproject.toml?raw";

// the version of pyproject.toml's [project] table
const project = pyproject.split(/^\[/m).find((table) => table.startsWith("project]"));
const pythonVersion = project?.match(/^version\s*=\s*"([^"]+)"/m)?.[1];
if (pythonVersion !== packageInfo.version) {
  throw new Error(
    `src_ts/package.json is at ${packageInfo.version} but src_py/pyproject.toml is at ${pythonVersion ?? "no version"}: bump both together`,
  );
}

export const RELEASE_VERSION = `v${packageInfo.version}`;
