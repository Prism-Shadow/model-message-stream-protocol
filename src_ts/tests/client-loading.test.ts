// Copyright 2025 Prism Shadow. and/or its affiliates
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

/**
 * Which provider SDKs a program has loaded. An SDK takes tens of milliseconds and megabytes, and a
 * program that reads the registry, or talks to one vendor, needs none of the others.
 */

type Mmsp = typeof import("../src");

let mmsp: Mmsp;

beforeEach(() => {
  jest.resetModules();
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  mmsp = require("../src") as Mmsp;
});

/** The provider SDKs among the modules loaded since the last reset. */
function loadedSdks(): string[] {
  const sdks = Object.keys(require.cache).flatMap(
    (file) =>
      /node_modules\/(openai|@anthropic-ai\/[^/]+|@google\/genai)\//.exec(
        file.replace(/\\/g, "/"),
      )?.[1] ?? [],
  );
  return [...new Set(sdks)].sort();
}

test("importing the package and reading the registry loads no provider's SDK", () => {
  expect(mmsp.listSupportedModels().length).toBeGreaterThan(0);
  expect(loadedSdks()).toEqual([]);
});

test.each([
  ["openai-official", ["openai"]],
  ["openai-chat", ["openai"]],
  ["ant-messages", ["@anthropic-ai/sdk"]],
  ["google-official", ["@google/genai"]],
])("the %s client loads its own provider's SDK alone", (clientType, sdks) => {
  new mmsp.AutoLLMClient({
    model: "any-model",
    clientType,
    apiKey: "test-key",
  });
  expect(loadedSdks()).toEqual(sdks);
});
