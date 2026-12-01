# nestjs profile

The engineering rules for a Node.js API built with NestJS, written for NestJS 12. This profile wins over the shared rules in `engineering.md`, and the project rules in `docs/engineering.md` win over it (`docs/adr/0011`).

Each rule is one bullet that starts with a bold name, such as `**Catch narrowly.**`. A rule that overrides a shared rule ends with `Replaces: engineering.md **<name>**`. A rule earns its place only as a choice between valid options, or as a habit that agents get wrong although they know better.

## Structure

- **One module per feature.** A feature folder, such as `src/notes/`, holds its module, controller, service, schemas, and tests. Do not add top-level layer folders such as `controllers/`, `services/`, `repositories/`, or `dtos/`. The root `AppModule` only imports modules and registers app-wide providers. Source: NestJS Modules; NestJS agent skills.
- **Thin controllers.** A controller method reads its parameters, calls one service method, and sets the status code. The rules and the data access live in the service. A service does not use `Request`, `Response`, or `@Res()`, so a queue worker or a test can call it. Source: NestJS Controllers; NestJS agent skills.
- **Controller, service, and the ORM's repository.** A feature has a controller and a service, also when the service has one caller. The service uses the ORM's own repository or client. Do not add a repository class that wraps it, a base class for controllers or services, or an interface and token for a provider with one implementation. An interface and token are for a second implementation, such as a second payment provider. Each concept has one obvious place, with a name that you can find with grep. Source: NestJS agent skills; Ousterhout. Replaces: engineering.md **Few layers.**
- **Constructor injection only.** A provider gets other providers through its constructor. Code does not call `new` on a provider. An outside client, such as a database client or an SDK, is a provider made with `useFactory`, so a test can swap it. Import an injected class with a value import, never with `import type`: the injector reads the type at run time. Source: NestJS Providers; NestJS Custom providers; NestJS agent skills.
- **App-wide providers in the root module.** Register a global pipe, filter, guard, or interceptor as an `APP_PIPE`, `APP_FILTER`, `APP_GUARD`, or `APP_INTERCEPTOR` provider in `AppModule`. Do not register it with `app.useGlobalPipes()` or a sibling in `main.ts`: a test app from `Test.createTestingModule` does not run `main.ts`. Source: NestJS Pipes; NestJS Testing.
- **Settings read once.** `ConfigModule.forRoot` parses the environment variables with a schema at startup, and fails on the first wrong value with a message that names the variable. Other code gets the parsed values through `ConfigService` or a `registerAs` namespace. A module's options come from `forRootAsync` with `useFactory`. `main.ts` gets the port from `ConfigService`, not from `process.env`. No other code reads `process.env`, except a script in `scripts/`, which may read it once at its start. Source: NestJS Configuration.
- **Close clients on shutdown.** `main.ts` calls `app.enableShutdownHooks()`. A provider that opens a connection, a timer, or a consumer closes it in `onModuleDestroy` or `beforeApplicationShutdown`. Source: NestJS Lifecycle events.
- **No circular dependencies.** Do not use `forwardRef()`. A cycle between two modules or providers means that a boundary is wrong. Move the shared part into a third module, register the repository you need in your own module, or send an event. Source: NestJS Circular dependency; NestJS agent skills.
- **Fakes through the testing module.** A test builds the app with `Test.createTestingModule`, swaps a boundary provider, such as an outside client, with `overrideProvider`, and sends requests with Supertest to `app.getHttpServer()`. It does not mock a module path of the app with `vi.mock`. Source: NestJS Testing.

## Naming

- **Nest file names.** File names are kebab-case `<name>.<kind>.ts`, such as `notes.module.ts`, `notes.controller.ts`, and `notes.service.ts`, with the schemas in `notes.schemas.ts`. Classes are PascalCase with the kind as suffix, such as `NotesService`. A schema constant ends in `Schema`, such as `createNoteSchema`, and its inferred type drops the suffix, such as `CreateNote`. Source: NestJS First steps; NestJS agent skills.
- **Test files named by their seam.** A unit test is `<name>.spec.ts` next to its file. A test over HTTP is `test/<feature>.e2e-spec.ts`. Both run in Vitest, as `nest new` sets them up. Source: NestJS Testing.
- **No grab-bag modules.** No `utils.ts`, `helpers.ts`, `common.ts`, or `misc.ts`, and no `SharedModule` or `CommonModule` that collects unrelated providers. Name a file or a module after the concept it holds. Source: Ousterhout; NestJS agent skills.
- **No barrel files.** No `index.ts` that only re-exports other files. Import from the file that holds the code. In Nest, a barrel file makes circular imports easy, and they show up as `undefined` providers at startup. Source: NestJS Circular dependency.

## Libraries

- **The APIs of the installed NestJS version.** Write for the major version in `package.json`, not from memory of an older one. From 11, the Express adapter runs Express 5: a wildcard route has a name, such as `files/*path`, and a query string parses flat. From 12, Nest's packages are ESM only, and a project from `nest new` is ESM: a relative import ends in `.js`. Source: NestJS Migration guide; NestJS agent skills.
- **First-party packages first.** Before you add a library or write your own, use Nest's first-party package for the job, such as `@nestjs/config`, `@nestjs/throttler`, `@nestjs/terminus`, or `@nestjs/schedule`. Source: NestJS agent skills.
- **pnpm with exact versions.** Use pnpm through Corepack, with the version in the `packageManager` field. Add a dependency with `pnpm add --save-exact`, commit `pnpm-lock.yaml`, and install with `pnpm install --frozen-lockfile` in CI. No npm or Yarn lockfile next to it. Source: pnpm docs; Node.js Corepack.
- **Strict TypeScript.** `tsconfig.json` has `strict` on. No `any`, no `@ts-ignore`, and no `as` cast of outside data. A `@ts-expect-error` has a comment with its reason. Turn `typescript/no-explicit-any` back on in `.oxlintrc.json`, which `nest new` turns off. `experimentalDecorators` and `emitDecoratorMetadata` stay on, because dependency injection needs them. Source: TypeScript strict; oxlint no-explicit-any.
- **oxlint, Prettier, tsc, Vitest, and Supertest.** Lint with `oxlint --type-aware`, format with Prettier, type-check with `tsc --noEmit`, test with Vitest and its V8 coverage, and send test requests with Supertest, as `nest new` sets them up. Run the app through the Nest CLI or `tsc`, not `tsx`, which emits no decorator metadata. Do not add ESLint next to oxlint, Jest, or a second test runner. Source: NestJS Testing; NestJS agent skills; oxlint docs.
- **Logger, not console.** Each class logs through its own `new Logger(<class>.name)`, with structured values. App code does not call `console.log`. A script in `scripts/` may print the output that its user reads. Source: NestJS Logger; oxlint no-console.
- **Schema changes through migrations.** When the project has a relational database, each change to its schema is a migration of its ORM, such as a `drizzle-kit` or TypeORM migration. Use the first-party `@nestjs/drizzle` or `@nestjs/typeorm`. Do not use `synchronize: true` outside a throwaway development database. Source: NestJS TypeORM; NestJS Drizzle.
- **fetch, not an HTTP client package.** Call other services with the built-in `fetch`, from a provider. Do not add axios, `@nestjs/axios`, got, or node-fetch. Source: Node.js fetch.

## Error handling

- **Parse outside data at the boundary.** Data from outside the code goes through a Zod schema where it enters. From NestJS 12.1, a request body, parameter, or query has a schema on its decorator, such as `@Body({ schema: createNoteSchema })`, and `StandardSchemaValidationPipe` is an `APP_PIPE`. The environment goes through the schema of `ConfigModule`, and an answer of another service through a schema in the provider that calls it. The TypeScript type comes from the schema with `z.infer`. Code behind the boundary trusts the parsed value. Source: NestJS Validation; Zod docs.
- **Nest exceptions for expected failures.** A service throws Nest's exception for a failure that a client can cause, such as `NotFoundException` or `ConflictException`. It does not return `null` or an error code for each controller to translate. Any other error becomes a 500. Source: NestJS Exception filters; NestJS agent skills.
- **One error body shape.** Every error response has Nest's shape `{ statusCode, message, error }`. When the project needs another shape, one global filter, registered as `APP_FILTER`, builds every error response. It keeps the status of each `HttpException`, including the 400 of the validation pipe and the 401 of a guard. It turns any other error into a 500 and logs it once with `Logger`. Source: NestJS Exception filters; NestJS agent skills.
- **Check the error type in a catch.** A `catch` handles the error types it expects, checked with `instanceof` or a type guard, and throws the rest again. A `catch` with no check is allowed only around one call that can throw only the error it handles, such as `JSON.parse`. Do not catch only to log and throw again. Source: TypeScript unknown in catch; NestJS agent skills.
- **Await every promise.** Code awaits or returns each promise. A floating promise loses its error, and an unhandled rejection stops the Node process. Work that must not hold up the request goes to a queue, such as `@nestjs/bullmq`, or to an event. Keep `typescript/no-floating-promises` on. Source: oxlint no-floating-promises; NestJS Queues.

## Metrics

| Metric | Tool | Command | Threshold |
|---|---|---|---|
| `complexity` | oxlint `complexity` rule | `pnpm exec oxlint -c <metric config> --format json <files>`, with a metric config that holds only `{"rules": {"eslint/complexity": ["warn", {"max": 0}]}}`; each `complexity` message gives one function's value | shared |
| `crap` | Vitest V8 coverage and oxlint | `pnpm exec vitest run --config <metric config> --coverage --coverage.reporter=json --coverage.include=<source paths>`, with a metric Vitest config that extends the project's `vitest.config.ts` with `mergeConfig` and changes only `include`, to both `**/*.spec.ts` and `test/**/*.e2e-spec.ts`, so one run covers the unit tests and the e2e tests, and the oxlint complexity of each function; a module that no test imports counts as 0% covered | shared |
| `duplication` | jscpd | `node_modules/.bin/jscpd --min-tokens 50 --format typescript --reporters json --absolute <paths>` | shared |
| `file length` | line count | the line count of the file | shared |

An anonymous function, such as an arrow function, has no name, so `Where` names it by its first line at the head, as `<path>:<line>`. The report finds its `Base` through the diff: it maps the head line to the base line with the hunks of `git diff <merge base>`, so a function that only shifted keeps its base value. A function whose first line the PR adds has `—`.

`crap` skips the tests, `**/*.spec.ts` and `test/`, and `src/main.ts`, which the testing module does not run. `duplication` skips the tests, `**/*.spec.ts` and `test/`, and the migration folders `**/migrations/` and `drizzle/`. Both skip `dist/`.

jscpd is a dev dependency at an exact version, added with `pnpm add --save-dev --save-exact`. The e2e tests run in the same process through Supertest, so V8 coverage sees the controllers, and `crap` does not skip them.

## Sources

- NestJS Modules: [Modules](https://docs.nestjs.com/modules)
- NestJS Controllers: [Controllers](https://docs.nestjs.com/controllers)
- NestJS Providers: [Providers](https://docs.nestjs.com/providers)
- NestJS Custom providers: [Custom providers](https://docs.nestjs.com/fundamentals/custom-providers)
- NestJS Pipes: [Pipes](https://docs.nestjs.com/pipes)
- NestJS Testing: [Testing](https://docs.nestjs.com/fundamentals/testing)
- NestJS Configuration: [Configuration](https://docs.nestjs.com/application/configuration)
- NestJS Lifecycle events: [Lifecycle events](https://docs.nestjs.com/fundamentals/lifecycle-events)
- NestJS Circular dependency: [Circular dependency](https://docs.nestjs.com/fundamentals/circular-dependency)
- NestJS First steps: [First steps](https://docs.nestjs.com/first-steps)
- NestJS Migration guide: [Migration guide](https://docs.nestjs.com/migration-guide)
- NestJS Logger: [Logger](https://docs.nestjs.com/application/logger)
- NestJS TypeORM: [TypeORM](https://docs.nestjs.com/data/typeorm)
- NestJS Drizzle: [Drizzle](https://docs.nestjs.com/data/drizzle)
- NestJS Validation: [Validation](https://docs.nestjs.com/application/validation)
- NestJS Exception filters: [Exception filters](https://docs.nestjs.com/exception-filters)
- NestJS Queues: [Queues](https://docs.nestjs.com/application/queues)
- NestJS agent skills: [@nestjs/skills](https://www.npmjs.com/package/@nestjs/skills)
- TypeScript strict: [strict](https://www.typescriptlang.org/tsconfig/#strict)
- TypeScript unknown in catch: [useUnknownInCatchVariables](https://www.typescriptlang.org/tsconfig/#useUnknownInCatchVariables)
- Zod docs: [Zod](https://zod.dev/)
- pnpm docs: [pnpm add](https://pnpm.io/cli/add)
- Node.js Corepack: [Corepack](https://nodejs.org/api/corepack.html)
- Node.js fetch: [fetch](https://nodejs.org/api/globals.html#fetch)
- oxlint docs: [Oxlint](https://oxc.rs/docs/guide/usage/linter.html)
- oxlint no-explicit-any: [typescript/no-explicit-any](https://oxc.rs/docs/guide/usage/linter/rules/typescript/no-explicit-any.html)
- oxlint no-console: [eslint/no-console](https://oxc.rs/docs/guide/usage/linter/rules/eslint/no-console.html)
- oxlint no-floating-promises: [typescript/no-floating-promises](https://oxc.rs/docs/guide/usage/linter/rules/typescript/no-floating-promises.html)
- oxlint complexity: [eslint/complexity](https://oxc.rs/docs/guide/usage/linter/rules/eslint/complexity.html)
- Vitest coverage: [Coverage](https://vitest.dev/guide/coverage)
- jscpd: [jscpd](https://github.com/kucherenko/jscpd)
- Ousterhout: [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php)
