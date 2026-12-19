# nextjs profile

The engineering rules for a Next.js web app with the App Router and TypeScript, at the Next.js major version in the project's `package.json`.

## Structure

- **The App Router only.** Pages, layouts, and Route Handlers live in the `app/` folder, in `src/app/` when the project has `src/`. No `pages/` folder. Source: Next.js Project Structure.
- **Logic in lib, not in app.** Reading data, parsing it, and computing with it live in modules in the `lib/` folder, in `src/lib/` when the project has `src/`, one module per concept, named after it. A file in `app/` reads its input, calls those modules, and renders. Source: Next.js Project Structure; Ousterhout.
- **Server Components by default.** A component is a Server Component unless it needs state, an effect, an event handler, or a browser API. Put `"use client"` on the smallest component that needs it, as low in the tree as it can go, and pass server data to it as props. Source: Next.js Server and Client Components.
- **Read data in the server component.** A Server Component or Server Action calls the lib function that reads the data. It does not `fetch` a Route Handler of its own app. A Route Handler is for a client outside the React tree, such as a health check or a webhook. Source: Next.js Fetching Data; Next.js Route Handlers.
- **Mark server-only modules.** A module that reads a secret, a server-only setting, or the file system imports `server-only`, so that a Client Component import of it fails the build. Source: Next.js Server and Client Components.
- **Plain-Node loaders run with react-server.** A plain Node script, such as a start script or a verify script, that loads a module of `lib/` (`src/lib/` when the project has `src/`) that imports `server-only` runs Node with `--conditions=react-server` on its command line, never in `NODE_OPTIONS`. A script that loads only modules that do not import `server-only` needs no flag. The reason: `server-only` throws outside the `react-server` condition, and in `NODE_OPTIONS` the flag also reaches a child process, such as `next start`, which then loads React's server build. Source: Next.js Server and Client Components; Node.js --conditions; Node.js NODE_OPTIONS.
- **Server Actions are public endpoints.** Each Server Action parses its input with a schema, and checks that the caller may do the action, as a public POST endpoint does. It does not trust that only its own form calls it. Source: Next.js Data Security.
- **Settings read once.** One settings module parses the environment variables into typed values, and fails on the first wrong value with a message that names the variable. Other code gets the parsed settings and does not read `process.env`, except a script in `scripts/`, which may read it once at its start. Only a value the browser must see has the `NEXT_PUBLIC_` prefix. Source: Next.js Environment Variables.
- **Caching stated per route.** Each page and Route Handler that reads live data states how it is cached, in its own file: with the route segment config, such as `export const dynamic`, or with `"use cache"` and `cacheLife` when the project enables Cache Components. Do not rely on the default, which changed between Next.js 14, 15, and 16. Source: Next.js Caching; Next.js Route Segment Config.

## Naming

- **Kebab-case file names.** File and folder names are kebab-case, such as `order-total.ts`. Next.js special files keep their names, such as `page.tsx`, `layout.tsx`, `route.ts`, `not-found.tsx`, and `error.tsx`, and route segment folders keep the Next.js syntax, such as `[slug]`, `(group)`, `_private`, and `@slot`. A component is PascalCase inside its file. Source: Next.js Project Structure.
- **Test files named by their seam.** A unit test is `<module>.test.ts` next to its module and runs in Vitest. A test over HTTP is a Playwright `<feature>.spec.ts` in `e2e/`. The design checks of the gallery are Playwright `*.spec.ts` files in `tests/design/`, as `gallery.md` says. Source: Vitest docs; Playwright docs.
- **No grab-bag modules.** No `utils.ts`, `helpers.ts`, `common.ts`, or `misc.ts`. Name a module after the concept it holds. Source: Ousterhout.
- **No barrel files.** No `index.ts` that only re-exports other modules. Import from the module that holds the code, with the `@/` path alias across folders. Source: Next.js optimizePackageImports; Next.js Absolute Imports and Module Path Aliases.

## Libraries

- **The APIs of the installed Next.js version.** Write for the major version in `package.json`, not from memory of an older one. From 15, `params`, `searchParams`, `cookies()`, and `headers()` are async and are awaited. From 16, `proxy.ts` replaces `middleware.ts`, and `next lint` is gone: lint with `eslint`. Source: Next.js Upgrading to 15; Next.js Upgrading to 16.
- **pnpm with exact versions.** Use pnpm through Corepack, with the version in the `packageManager` field. Add a dependency with `pnpm add --save-exact`, commit `pnpm-lock.yaml`, and install with `pnpm install --frozen-lockfile` in CI. No npm or Yarn lockfile next to it. Source: pnpm docs; Node.js Corepack.
- **Strict TypeScript.** `tsconfig.json` has `strict` on. No `any`, no `@ts-ignore`, and no `as` cast of outside data. A `@ts-expect-error` has a comment with its reason. Source: TypeScript strict; typescript-eslint no-explicit-any.
- **ESLint, Prettier, tsc, Vitest, and Playwright.** Lint with ESLint and `eslint-config-next` in a flat config, format with Prettier, type-check with `tsc --noEmit`, unit-test with Vitest and its V8 coverage, and test over HTTP with Playwright. Do not add Jest, a second formatter, or a second test runner. Source: Next.js ESLint; Next.js Vitest; Next.js Playwright.
- **fetch, not an HTTP client package.** Server code calls other services with the built-in `fetch`. Do not add axios, got, or node-fetch. Source: Next.js Fetching Data.
- **Group with Map.groupBy.** Group values by a key with the built-in `Map.groupBy` or `Object.groupBy`. Do not write a loop that builds the groups, such as `map.set(key, [...(map.get(key) ?? []), value])`, and do not write a local helper for it. The built-ins need Node 21 or later, and `ES2024` or later in the `lib` of `tsconfig.json`. A project below that floor does not follow this rule. Source: MDN Map.groupBy.

## Error handling

- **Parse outside data at the boundary.** Data from outside the code, such as environment variables, files, API answers, form data, and search params, goes through a Zod schema where it enters. The TypeScript type comes from the schema with `z.infer`. Code behind the boundary trusts the parsed value and does not check it again. Source: Zod docs; Next.js Data Security.
- **Expected failures are values.** A failure that can happen in normal use, such as a failed read of an outside service, a missing record, or invalid form input, is a value that the page renders, such as a notice, or a call to `notFound()`. A Server Action returns it to the form. It is not thrown to an error boundary. Source: Next.js Error Handling.
- **An error page for the unexpected.** The app has an `error.tsx` at the root of `app/`, which shows a page in the app's own look for an unexpected error, and a `global-error.tsx` for an error in the root layout. Source: Next.js Error Handling.
- **Rethrow Next.js control flow.** `notFound()`, `redirect()`, and `forbidden()` work by throwing. A `try` block around code that calls them calls `unstable_rethrow(error)` first in its `catch`, or the call sits outside the `try`. Source: Next.js unstable_rethrow.
- **Check the error type in a catch.** A `catch` handles the error types it expects, checked with `instanceof` or a type guard, and throws the rest again. A `catch` with no check is allowed only around one call that can throw only the error it handles, such as `JSON.parse`. Source: TypeScript unknown in catch; ESLint no-useless-catch.
- **No stray console output.** App code does not call `console.log`. Code that handles an error it cannot show the user logs it once with `console.error`, where it handles it. A script in `scripts/` may print the output that its user reads. Source: ESLint no-console.

## Metrics

| Metric | Tool | Command | Threshold |
|---|---|---|---|
| `complexity` | ESLint `complexity` rule | `pnpm exec eslint --rule 'complexity: [warn, 0]' --format json <files>`, with the project's own ESLint config, so it parses TypeScript and TSX; each `complexity` message gives one function's value | shared |
| `crap` | Vitest V8 coverage and ESLint | `pnpm exec vitest run --coverage --coverage.reporter=json --coverage.include=<source paths>`, with the ESLint complexity of each function; a module that no unit test imports counts as 0% covered | shared |
| `duplication` | jscpd | `node_modules/.bin/jscpd --min-tokens 50 --format typescript,tsx --reporters json --absolute <paths>` | shared |
| `file length` | line count | the line count of the file | shared |

An anonymous function, such as an arrow function, is named by its line at the head in `Where`, as `<path>:<line>`. The report finds its `Base` through the diff: it maps the head line to the base line with the hunks of `git diff <merge base>`, so a function that only shifted keeps its base value. A function whose first line the PR adds has `—`.

`crap` skips the `app/` folder, the tests, and `scripts/`: Playwright covers `app/` over HTTP, and Vitest cannot see that coverage. `duplication` skips the tests: `e2e/`, `tests/`, and `**/*.test.ts`. Both skip `.next/` and `next-env.d.ts`.

jscpd is a dev dependency at an exact version, added with `pnpm add --save-dev --save-exact`. `--coverage.include` lists the source paths, so a module that no unit test imports counts as 0% covered.

## Sources

- Next.js Project Structure: [Project structure and organization](https://nextjs.org/docs/app/getting-started/project-structure)
- Next.js Server and Client Components: [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components)
- Node.js --conditions: [`--conditions=condition`](https://nodejs.org/api/cli.html#-conditionscondition)
- Node.js NODE_OPTIONS: [`NODE_OPTIONS=options...`](https://nodejs.org/api/cli.html#node_optionsoptions)
- Next.js Fetching Data: [Fetching Data](https://nextjs.org/docs/app/getting-started/fetching-data)
- Next.js Route Handlers: [route.js](https://nextjs.org/docs/app/api-reference/file-conventions/route)
- Next.js Data Security: [How to think about data security in Next.js](https://nextjs.org/docs/app/guides/data-security)
- Next.js Environment Variables: [How to use environment variables in Next.js](https://nextjs.org/docs/app/guides/environment-variables)
- Next.js Caching: [Caching](https://nextjs.org/docs/app/getting-started/caching)
- Next.js Route Segment Config: [Route Segment Config](https://nextjs.org/docs/app/api-reference/file-conventions/route-segment-config)
- Next.js optimizePackageImports: [optimizePackageImports](https://nextjs.org/docs/app/api-reference/config/next-config-js/optimizePackageImports)
- Next.js Absolute Imports and Module Path Aliases: [Set up absolute imports and module path aliases](https://nextjs.org/docs/app/getting-started/installation#set-up-absolute-imports-and-module-path-aliases)
- Next.js Upgrading to 15: [How to upgrade to version 15](https://nextjs.org/docs/app/guides/upgrading/version-15)
- Next.js Upgrading to 16: [How to upgrade to version 16](https://nextjs.org/docs/app/guides/upgrading/version-16)
- Next.js ESLint: [ESLint Plugin](https://nextjs.org/docs/app/api-reference/config/eslint)
- Next.js Vitest: [How to set up Vitest with Next.js](https://nextjs.org/docs/app/guides/testing/vitest)
- Next.js Playwright: [How to set up Playwright with Next.js](https://nextjs.org/docs/app/guides/testing/playwright)
- Next.js Error Handling: [Error Handling](https://nextjs.org/docs/app/getting-started/error-handling)
- Next.js unstable_rethrow: [unstable_rethrow](https://nextjs.org/docs/app/api-reference/functions/unstable_rethrow)
- TypeScript strict: [strict](https://www.typescriptlang.org/tsconfig/#strict)
- TypeScript unknown in catch: [useUnknownInCatchVariables](https://www.typescriptlang.org/tsconfig/#useUnknownInCatchVariables)
- typescript-eslint no-explicit-any: [no-explicit-any](https://typescript-eslint.io/rules/no-explicit-any/)
- ESLint complexity: [complexity](https://eslint.org/docs/latest/rules/complexity)
- ESLint no-console: [no-console](https://eslint.org/docs/latest/rules/no-console)
- ESLint no-useless-catch: [no-useless-catch](https://eslint.org/docs/latest/rules/no-useless-catch)
- Zod docs: [Zod](https://zod.dev/)
- pnpm docs: [pnpm add](https://pnpm.io/cli/add)
- Node.js Corepack: [Corepack](https://nodejs.org/api/corepack.html)
- Vitest docs: [Getting Started](https://vitest.dev/guide/)
- Vitest coverage: [Coverage](https://vitest.dev/guide/coverage)
- Playwright docs: [Installation](https://playwright.dev/docs/intro)
- jscpd: [jscpd](https://github.com/kucherenko/jscpd)
- MDN Map.groupBy: [Map.groupBy()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map/groupBy)
- Ousterhout: [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php)
