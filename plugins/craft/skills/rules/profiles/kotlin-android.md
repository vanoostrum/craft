# kotlin-android profile

The engineering rules for an Android app in Kotlin with Jetpack Compose, written for Kotlin 2.x and the Android Gradle plugin (AGP) 9. A rule about one version says so. This profile wins over the shared rules in `engineering.md`, and the project rules in `docs/engineering.md` win over it (`docs/adr/0011`).

Each rule is one bullet that starts with a bold name, such as `**Catch narrowly.**`. A rule that overrides a shared rule ends with `Replaces: engineering.md **<name>**`. A rule earns its place only as a choice between valid options, or as a habit that agents get wrong although they know better.

## Structure

- **One activity with Compose screens.** The app has one activity, which hosts Compose. Each screen is a composable, and Jetpack Navigation moves between screens and handles deep links: Navigation 3 in a new app, and the Navigation version that an existing app already has. Add an activity only for an entry point that the system starts on its own, such as a share target. Source: Android architecture recommendations; Android Navigation 3.
- **A ViewModel per screen.** Each screen with state or actions has one `ViewModel`, which the screen-level composable or the navigation destination gets, never a reusable composable. It exposes the screen's state as a `StateFlow` property `uiState`, and takes user actions as function calls. Build `uiState` from a flow with `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), <initial state>)`, or keep a private `MutableStateFlow` and expose it read-only. A reusable composable takes its state and its callbacks as parameters, with a plain state holder class when it needs one. The ViewModel keeps the screen's state across configuration changes, so it is not the pass-through wrapper that **Few layers.** forbids. Source: Android architecture recommendations; Android UI layer; Compose state hoisting.
- **Data through repositories.** A ViewModel never reads a data source directly, such as a Room DAO, a DataStore, an API client, or a system service such as location. It reads through a repository, one per data concept, also when the repository has only one source. A repository exposes `suspend` functions for one-shot calls and a `Flow` for data that changes. It is a class: add an interface only when a test fake implements it too, so that the interface has two implementations. Source: Android architecture recommendations; Android data layer.
- **Use cases only for shared logic.** Add a use case class only when more than one ViewModel needs the same logic, or when the logic combines repositories. Do not add a use case that forwards one repository call. Source: Android domain layer; Ousterhout.
- **ViewModels without Android types.** A ViewModel holds no `Context`, `Activity`, `Resources`, `View`, or `Application`, and it extends `ViewModel`, not `AndroidViewModel`. The UI resolves string resources: the UI state carries a resource ID or a typed message. Source: Android architecture recommendations.
- **State, not one-off events.** The ViewModel handles a user action and updates `uiState` with the result. It does not send one-off events to the UI through a `Channel` or a `SharedFlow`. When the UI has shown a message or has navigated, it tells the ViewModel, which clears it from the state. Source: Android UI events.
- **Constructor injection.** A class gets its repositories, data sources, dispatchers, and clock through its constructor. Do not add an `object` or a `getInstance()` that holds a client, a database, or state of your own: the dependency container or the `Application` creates the one instance. Source: Android dependency injection; Android manual dependency injection.
- **Dispatchers and the clock are inputs.** A class that runs blocking work takes a `CoroutineDispatcher` in its constructor, and does not name `Dispatchers.IO` inside. A `suspend` function is main-safe: it switches with `withContext` itself, so its callers never wrap it. Code with a rule about time takes the time as a parameter or an injected clock, and does not call `System.currentTimeMillis()` or `Instant.now()` inside the rule. Source: Android coroutines best practices.
- **No GlobalScope.** Work that must outlive a screen runs in an application `CoroutineScope` that the container injects, or in WorkManager when it must survive the process. Do not use `GlobalScope`, or a `CoroutineScope` that a class creates for itself. Source: Android coroutines best practices.

## Naming

- **The Kotlin coding conventions.** Names and files follow them. A file that holds one class is named after the class. A file of top-level functions is named in UpperCamelCase after what the functions do. Folders follow the packages, without the common root package. A composable function that emits UI is a PascalCase noun. Source: Kotlin coding conventions.
- **No grab-bag files.** No `Utils.kt`, `Helpers.kt`, `Extensions.kt`, `Constants.kt`, or `Common.kt`. Put an extension that every user of a type needs in the file of the type, and an extension that one caller needs next to that caller. Source: Kotlin coding conventions; Ousterhout.
- **Names from the architecture guide.** A screen's types are `<Screen>ViewModel` and `<Screen>UiState`, and a repository is `<Concept>Repository`. The implementation of an interface is named for how it differs, such as `OfflineFirstNewsRepository`, or `Default<Name>` when nothing differs, never `<Name>Impl`. A test fake is `Fake<Name>`. Source: Android architecture recommendations.
- **The narrowest visibility.** A declaration that only its own file uses is `private`, and one that only its module uses is `internal`. Do not widen a declaration, or mark it `@VisibleForTesting`, only so that a test can reach it: test through the API that the callers use. Source: Kotlin visibility modifiers.
- **Tests named by behavior.** A test class is `<Class>Test`, in the package of its class, in `src/test/` for a local test and in `src/androidTest/` for an instrumented test. A local test function says the behavior in backticks, such as `` fun `an empty cart has a total of zero`() ``. An instrumented test function uses camelCase or underscores, unless the app's minimum SDK is 30 or higher, because Android runs names with spaces only from API level 30. Source: Kotlin coding conventions; Android testing fundamentals.

## Libraries

- **The APIs of the installed AGP and Kotlin versions.** Write for the versions in the version catalog, not from memory of older ones. From AGP 9, Kotlin is built in: do not apply the `org.jetbrains.kotlin.android` plugin. From Kotlin 2.0, Compose uses the Compose Compiler Gradle plugin `org.jetbrains.kotlin.plugin.compose` at the Kotlin version, not `kotlinCompilerExtensionVersion`. Use KSP, not kapt, for each annotation processor that supports it. Source: AGP 9.0 release notes; Built-in Kotlin; Compose compiler setup; Migrate to KSP.
- **A version catalog with exact versions.** Declare dependencies and plugins in `gradle/libs.versions.toml` with exact versions, and refer to them in the build files as `libs.<name>`. No `+`, no version range, and no version in a build file. Use the BOM of a library family that ships one, such as the Compose BOM. Commit the Gradle wrapper. Source: Version catalogs.
- **Jetpack Compose for UI.** New screens use Jetpack Compose with Material 3. Do not add XML layouts, Fragments, or View-based screens in new code. Collect a `StateFlow` in a composable with `collectAsStateWithLifecycle`, not `collectAsState`. Run lifecycle work with `LifecycleStartEffect` or `LifecycleResumeEffect`, not by overriding `onResume` or `onStart`. Source: Android architecture recommendations.
- **Coroutines and Flow, not callbacks.** Asynchronous code uses `suspend` functions, `Flow`, and `StateFlow`. Do not add RxJava, `LiveData`, `AsyncTask`, `Handler` posts, or callback interfaces in new code. Wrap a callback API once, with `suspendCancellableCoroutine` or `callbackFlow`. Source: Android coroutines best practices; Android architecture recommendations.
- **Hilt or manual injection.** Use Hilt, with KSP, when the app has more than one screen with a ViewModel, uses WorkManager, or scopes ViewModels to the navigation back stack. A smaller app wires its classes by hand, in a container that the `Application` holds. Do not add a second injection framework, such as Koin. Source: Android architecture recommendations; Android Hilt; Android manual dependency injection.
- **kotlinx.serialization for JSON.** Parse and write JSON with kotlinx.serialization and `@Serializable` classes. Do not add Gson, which ignores Kotlin's null safety and default values, or a second JSON library. Source: Kotlin serialization.
- **Room and DataStore.** When the app stores data, use Room for structured data, and Preferences DataStore or Proto DataStore for settings and other small data. Do not add new `SharedPreferences`, a raw `SQLiteOpenHelper`, or a second database library. Source: Android Room; Android DataStore.
- **Room migrations, never destructive.** When the app uses Room, it exports its schema to a committed folder, and each new database version has an `AutoMigration` or a `Migration` with a test. Do not call `fallbackToDestructiveMigration` in a release build: it deletes the user's data. Source: Room migrations.
- **Android Lint and ktlint.** Check the code with Android Lint, and format and lint it with ktlint, in the verify skill and in CI. Do not add a second formatter, such as ktfmt. detekt runs only for the metric report. Source: Android Lint; ktlint.
- **Local tests with fakes.** Test ViewModels, repositories, and logic with local JUnit tests in `src/test/`, with `runTest` from kotlinx-coroutines-test and a `TestDispatcher` injected in place of the real dispatchers. Use a fake of your own repository or data source, not a mocking library. Use MockK or Mockito only for a type of an outside SDK that you cannot fake. Use Robolectric only for code that needs the Android framework, and test the UI with the Compose test rule. Source: Android architecture recommendations; Android test doubles; Android testing flows; Compose testing.
- **Log without personal data.** Log through `android.util.Log` with a tag per class, or through the logging library that the project already has. App code does not call `println` or `printStackTrace`. Do not log personal data, tokens, or whole server responses: other apps with log access can read the device log. Source: Android security tips.

## Error handling

- **Exceptions for failures, values for outcomes.** An outside system that fails, such as the network, the disk, or the database, throws. The ViewModel catches the exception types that it expects, such as `IOException`, in the coroutine that it launches, and turns them into UI state. An outcome that the caller handles as normal flow, such as a missing record or invalid input, is a value: a nullable return or a sealed interface. Do not wrap every call in `Result`. Source: Kotlin exceptions; Android coroutines best practices.
- **Never swallow cancellation.** Do not use `runCatching`, or a `catch` of `Exception` or `Throwable`, around a `suspend` call, unless the `catch` rethrows `CancellationException`. A loop of blocking work calls `ensureActive()` before each step. Source: Android coroutines best practices; Kotlin cancellation; Kotlin coroutine exceptions.
- **Catch specific exceptions.** A `catch` names the exception type that it handles, such as `IOException`. A `catch` of `Exception` or `Throwable` is allowed only at the top of a worker or of a process, where it logs the error and rethrows `CancellationException`. Source: Android coroutines best practices.
- **No !! on run-time nulls.** Do not use `!!` on a value that can be missing at run time, such as outside data, an intent extra, a navigation argument, or a platform call that can return null. Use `?:`, a safe call, or `requireNotNull` with a message. Use `require()`, `check()`, and `error()` for a broken invariant that a test would find. Source: Kotlin null safety; Kotlin exceptions.
- **Tell the user what failed.** An error from a user action reaches the user through the UI state, as an inline message or a snackbar that says what to do, and the code logs it. Do not only log a failure that the user must know about, such as a save that did not happen. Source: Android UI layer; Android UI events.
- **Parse outside data at the boundary.** JSON, intent extras, deep links, navigation arguments, and stored values become typed values where they enter: `@Serializable` classes for JSON, mapped to the app's own models in the data layer. Code behind the boundary trusts the typed value. Source: Kotlin serialization; Android architecture recommendations.

## Metrics

| Metric | Tool | Command | Threshold |
|---|---|---|---|
| `complexity` | detekt `CyclomaticComplexMethod` rule | `java -jar detekt-cli-<version>-all.jar --input <paths> --config <metric config> --report xml:<report>`, with an exact detekt version and a metric config in which `CyclomaticComplexMethod` is the only active rule, with `threshold: 1` and `ignoreNestingFunctions: true`; each finding gives one function's value; the report reads the XML and ignores exit code 2, which detekt returns when the findings pass `build: maxIssues` | shared |
| `crap` | Kover and detekt | `./gradlew koverXmlReport<Variant>`, such as `koverXmlReportDebug`, in an Android module, and `./gradlew koverXmlReport` in a Kotlin JVM module, with the Kover plugin at an exact version; a function's coverage comes from the per-line counters of its source file in the XML, over the lines from its first line to its last line, so the lambdas inside it count; with the detekt complexity of each function; a class that no local test loads counts as 0% covered | shared |
| `duplication` | jscpd | `npx --yes jscpd@<version> --min-tokens 50 --format kotlin --reporters json --absolute <paths>`, with an exact version that the project pins in its verify skill and CI | shared |
| `file length` | line count | the line count of the file | shared |

detekt counts the complexity of a function as 1, plus each `if`, loop, `when` entry, `catch`, `?:`, `&&`, `||`, `break`, and `continue`, also inside its lambdas. With `ignoreNestingFunctions: true`, it does not count scope functions, such as `let` and `apply`, which are not branches.

`Where` names a function as `<path>:<Class>.<function>` with the path from the repo root and each enclosing class or object joined with `.`, such as `app/src/main/kotlin/com/example/cart/CartViewModel.kt:CartViewModel.addItem`. A top-level function, an extension function included, has no class prefix. A local function also names its outer function, such as `CartViewModel.addItem.validate`, and a member of a companion object reads `<Class>.Companion.<function>`. When two functions in one file give the same `Where` at the head or at the base, such as overloads, each is named by its first line at the head instead, as `<path>:<line>`, and so is an anonymous function. The report finds its `Base` through the diff: it maps the head line to the base line with the hunks of `git diff <merge base>`, so a function that only shifted keeps its base value. A function whose first line the PR adds has `—`.

`crap` measures only `src/main/` of each module: it skips the tests, `src/test/` and `src/androidTest/`, and it skips functions annotated `@Composable`, which Kover excludes with `annotatedBy`, because instrumented tests cover them on a device, where Kover does not measure. `complexity` still measures composables. `duplication` skips the tests. Every metric skips `build/` folders, generated code, and the Gradle build files (`*.gradle.kts`).

The detekt CLI jar is a tool at an exact version, which the project downloads in its verify skill and CI. Kover is a Gradle plugin in the version catalog.

## Sources

- Kotlin coding conventions: [Coding conventions](https://kotlinlang.org/docs/coding-conventions.html)
- Kotlin visibility modifiers: [Visibility modifiers](https://kotlinlang.org/docs/visibility-modifiers.html)
- Kotlin null safety: [Null safety](https://kotlinlang.org/docs/null-safety.html)
- Kotlin exceptions: [Exceptions](https://kotlinlang.org/docs/exceptions.html)
- Kotlin coroutine exceptions: [Coroutine exceptions handling](https://kotlinlang.org/docs/exception-handling.html)
- Kotlin cancellation: [Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- Kotlin serialization: [Serialization](https://kotlinlang.org/docs/serialization.html)
- Android architecture recommendations: [Recommendations for Android architecture](https://developer.android.com/topic/architecture/recommendations)
- Android UI layer: [UI layer](https://developer.android.com/topic/architecture/ui-layer)
- Android UI events: [UI events](https://developer.android.com/topic/architecture/ui-layer/events)
- Android data layer: [Data layer](https://developer.android.com/topic/architecture/data-layer)
- Android domain layer: [Domain layer](https://developer.android.com/topic/architecture/domain-layer)
- Android coroutines best practices: [Best practices for coroutines in Android](https://developer.android.com/kotlin/coroutines/coroutines-best-practices)
- Android dependency injection: [Dependency injection in Android](https://developer.android.com/training/dependency-injection)
- Android manual dependency injection: [Manual dependency injection](https://developer.android.com/training/dependency-injection/manual)
- Android Hilt: [Dependency injection with Hilt](https://developer.android.com/training/dependency-injection/hilt-android)
- Android Navigation 3: [Navigation 3](https://developer.android.com/guide/navigation/navigation-3)
- Compose state hoisting: [Where to hoist state](https://developer.android.com/develop/ui/compose/state-hoisting)
- Compose compiler setup: [Compose compiler and dependencies](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler)
- Compose testing: [Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- AGP 9.0 release notes: [Android Gradle plugin 9.0 release notes](https://developer.android.com/build/releases/agp-9-0-0-release-notes)
- Built-in Kotlin: [Migrate to built-in Kotlin](https://developer.android.com/build/migrate-to-built-in-kotlin)
- Migrate to KSP: [Migrate from kapt to KSP](https://developer.android.com/build/migrate-to-ksp)
- Version catalogs: [Migrate your build to version catalogs](https://developer.android.com/build/migrate-to-catalogs)
- Android Room: [Save data in a local database using Room](https://developer.android.com/training/data-storage/room)
- Room migrations: [Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- Android DataStore: [DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- Android testing fundamentals: [Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals)
- Android test doubles: [Use test doubles in Android](https://developer.android.com/training/testing/fundamentals/test-doubles)
- Android testing flows: [Testing Kotlin flows on Android](https://developer.android.com/kotlin/flow/test)
- Android Lint: [Improve your code with lint checks](https://developer.android.com/studio/write/lint)
- Android security tips: [Security tips](https://developer.android.com/privacy-and-security/security-tips)
- ktlint: [ktlint](https://ktlint.github.io/ktlint/latest/)
- detekt CyclomaticComplexMethod: [Complexity rule set](https://detekt.dev/docs/rules/complexity/)
- detekt CLI: [Run detekt using the command line](https://detekt.dev/docs/gettingstarted/cli/)
- Kover: [Kover Gradle plugin](https://kotlin.github.io/kotlinx-kover/gradle-plugin/)
- jscpd: [jscpd](https://github.com/kucherenko/jscpd)
- Ousterhout: [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php)
