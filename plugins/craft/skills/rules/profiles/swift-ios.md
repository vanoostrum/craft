# swift-ios profile

The engineering rules for an iOS app in Swift 6 with SwiftUI, at the Swift and Xcode versions that the project pins, written for Swift 6.2 and later and Xcode 26.

## Structure

- **Logic in a local package.** Rules, calculations, and parsing live in a local Swift package that imports Foundation only, so `swift test` builds and tests it on any machine, Linux included. The app, widget, and extension targets hold the views, the code that calls Apple's UI and system frameworks, and the entry points. Source: Swift Package Manager.
- **A generated Xcode project.** When the project generates its Xcode project from a spec, such as XcodeGen's `project.yml`, edit the spec and never `project.pbxproj`, and do not commit the generated project. Source: XcodeGen.
- **Views without view models.** A SwiftUI view reads state and sends user actions. A view keeps its own state in `@State`, and shared state lives in an `@Observable` model that the view gets through `@Environment` or its initializer. Do not add a view model class that only passes data between one view and a model. A rule or a calculation goes into a function of the package, not into the view. Source: SwiftUI Managing model data; Ousterhout.
- **Dependencies through the initializer or the environment.** A type gets its store, its clock, and its outside clients through its initializer, and a view through `@Environment`. Do not add a `static let shared` singleton of your own type. The one exception is an instance that an object the system creates must read, such as an app or scene delegate, an App Intent, or a widget, when no initializer can carry it. A protocol over an outside client, such as the network or a payment SDK, has two implementations: the real type and a test fake. Do not add a protocol over your own types. Source: SwiftUI EnvironmentValues; Ousterhout.
- **The clock is an input.** Code with a rule about time takes the time as an input, and does not call `Date()` or `Date.now` inside the rule. A rule about the calendar or the wall clock takes a `Date` parameter, and code that waits or measures a duration takes a `Clock`. The code that calls the rule reads the real time. Source: Swift Clock.
- **UI code on the main actor.** Views, the observable models that views read, and the code that calls UIKit or SwiftUI run on the main actor: mark them `@MainActor`, or set the target's default actor isolation to `MainActor`, which Xcode 26 does for a new app target. Run slow work off the main actor in an `actor` or in an `@concurrent` function from Swift 6.2, not with `DispatchQueue` or `Task.detached`. Source: Swift 6 migration guide; Swift MainActor.
- **Test mode through launch arguments.** UI tests start the app with launch arguments that pick its test setup, such as an in-memory store, a fixed time, or seed data. The app parses them once at launch, in the package, and passes the result down. Source: XCUIApplication.

## Naming

- **The Swift API Design Guidelines.** Names follow them: clarity at the point of use, argument labels that read as a phrase, and Booleans that read as assertions, such as `isEmpty`. Source: Swift API Design Guidelines.
- **No grab-bag files.** No `Utils.swift`, `Helpers.swift`, `Extensions.swift`, `Constants.swift`, or `Common.swift`. Name a file after the main type or the concept it holds, and put an extension of another type in `<Type>+<Concept>.swift`. Source: Ousterhout.
- **The narrowest access level.** A declaration that only its own file uses is `private`. A package marks `public` only what another target calls. Do not widen the access of a declaration only so that a test can reach it: test through the API that the callers use. Source: Swift Access Control.
- **Tests named by behavior.** A test file is `<Type>Tests.swift` in the test target of its module. A test is a `@Test` function whose name or display name says the behavior, such as `@Test("An empty cart has a total of zero")`, in a `@Suite` struct per type. A UI test file is named after its flow, `<Flow>Tests.swift`, with one XCTest class whose test methods name the behavior, such as `testWrongPasswordShowsAnError`. Source: Swift Testing; XCUIApplication.

## Libraries

- **Swift 6 language mode.** Every target builds in the Swift 6 language mode, with complete concurrency checking. Do not silence a diagnostic with `@unchecked Sendable`, `nonisolated(unsafe)`, `@preconcurrency import`, or a `@preconcurrency` conformance, except around an Apple API that has no concurrency annotations, with a comment that names the API. Source: Swift 6 migration guide.
- **Swift Package Manager with pinned versions.** Add a package through Swift Package Manager, with an exact version. Commit `Package.resolved` of a local package and of a committed Xcode project. When the project generates its Xcode project, its spec holds the exact version, such as `exactVersion:` in XcodeGen's `project.yml`. No CocoaPods or Carthage. Source: Swift Package Manager; XcodeGen.
- **Apple frameworks first.** Before you add a package, use Apple's framework for the job, such as SwiftUI, Swift Charts, `URLSession`, `Codable`, `os.Logger`, WidgetKit, or App Intents. Do not add packages such as Alamofire, RxSwift, SnapKit, or Realm. Source: Apple Developer Documentation.
- **Observation, not ObservableObject.** Make a model `@Observable`, and use it with `@State`, `@Environment`, and `@Bindable`. Do not use `ObservableObject`, `@Published`, `@StateObject`, `@ObservedObject`, or `@EnvironmentObject` in new code. Source: SwiftUI Observation migration.
- **async/await, not callbacks.** New asynchronous code uses `async` functions, actors, and structured tasks. Do not add `DispatchQueue`, completion handlers, or Combine pipelines. Wrap a callback API of Apple once, with `withCheckedThrowingContinuation`. Start the async work of a view in its `.task` modifier, which cancels the work when the view goes away, or in a `Task` from a user action. Source: Swift Concurrency.
- **Swift Testing, and XCTest for UI tests.** Write unit and integration tests with Swift Testing: `@Test`, `#expect`, and `#require`. Use XCTest only for UI tests with `XCUIApplication`, and for performance tests, which Swift Testing does not support. Source: Swift Testing; Migrating from XCTest.
- **SwiftData or Core Data.** When the app stores data, use SwiftData, also when it syncs through the private CloudKit database. Use Core Data with `NSPersistentCloudKitContainer` only when users share records with each other, because SwiftData syncs only the private database. Keep a few settings in `UserDefaults` or `@AppStorage`, not in a store. Source: SwiftData syncing; Core Data sharing.
- **A CloudKit schema only grows.** When the app syncs with CloudKit, a model change only adds models or entities, and properties that are optional or have a default value. It never removes, renames, or retypes one. CloudKit cannot delete a record type or a field in production, and an older version of the app still reads the records. Source: CloudKit schema deploy.
- **The toolchain's swift format.** Format and lint with `swift format` from the Swift toolchain, with the project's `.swift-format`, and run `swift format lint --strict` in CI. Do not add SwiftFormat, or a SwiftLint lint step, next to it: SwiftLint runs only for the metric report. Source: swift-format.
- **Logger, not print.** Each type logs through a `Logger(subsystem:category:)` from `os`. App code does not call `print` or `NSLog`. A value in a log message stays private, which is the default, unless it holds no personal data: then mark it `privacy: .public`. Source: Logger; Generating log messages.

## Error handling

- **Error enums with plain throws.** A module throws its own `enum` that conforms to `Error`, with one case for each failure that a caller handles in its own way. Use plain `throws`. Use typed `throws(<Error>)` only inside a module, or where the set of errors can never grow, as SE-0413 advises. Source: Swift Error Handling; SE-0413.
- **No crash on a run-time failure.** Do not use `try!`, a force unwrap, or `fatalError` where the failure can happen at run time, such as a missing file, a lost connection, outside data, or a store that fails to load. Keep them for a programmer error that a test would find. Source: Swift Error Handling.
- **Catch the cases you handle.** A `catch` names the error type or case that it handles, such as `catch CartError.outOfStock`. A bare `catch` is allowed only where every error gets the same handling, and then it logs or shows the error. Source: Swift Error Handling.
- **Tell the user what failed.** An error from a user action reaches the user as an alert or an inline message that says what to do, and the code logs it. Do not only log a failure that the user must know about, such as a save that did not happen. Source: HIG Alerts.
- **Cancellation is not a failure.** Do not show a `CancellationError` to the user, and do not log it as an error. A long loop calls `try Task.checkCancellation()`. Source: Swift CancellationError; Swift Concurrency.
- **Parse outside data at the boundary.** JSON, launch arguments, deep links, notification payloads, and stored values go through `Codable` or a parse function into typed values where they enter. Code behind the boundary trusts the typed value. Source: Codable.

## Metrics

| Metric | Tool | Command | Threshold |
|---|---|---|---|
| `complexity` | SwiftLint `cyclomatic_complexity` rule | `swiftlint lint --config <metric config> --reporter json <paths>`, with a metric config that holds only `only_rules: [cyclomatic_complexity]` and `cyclomatic_complexity: {warning: 0}`, which leaves `ignores_case_statements` at its default `false`. SwiftLint counts the branch points of each function and initializer body, and reports each count over 0. A function's complexity is the count in its message plus 1, which is its McCabe count. A function with no message has no branch point, so its complexity is 1. SwiftLint skips a nested function in the count of its outer function, and gives the nested function a message of its own, so no function is counted twice | shared |
| `crap` | llvm-cov or xccov, and SwiftLint | `swift test --enable-code-coverage` for a local package, with the llvm-cov JSON at the path that `swift test --show-codecov-path` prints; on macOS, `xcodebuild test -enableCodeCoverage YES -resultBundlePath <bundle>` and `xcrun xccov view --report --json <bundle>` for the targets that are not a local Swift package; with the `complexity` value of each function, SwiftLint's count plus 1; a file that no test runs counts as 0% covered | shared |
| `duplication` | jscpd | `npx --yes jscpd@<version> --min-tokens 50 --format swift --reporters json --absolute <paths>`, with an exact version that the project pins in its verify skill and CI | shared |
| `file length` | line count | the line count of the file | shared |

`Where` names a function by its Swift name with its argument labels, in the form `<path>:<Type>.<name>(<labels>:)` with the path from the repo root, such as `Sources/Checkout/Cart.swift:Cart.add(_:quantity:)`. The name is in Swift's documentation form, such as `end(at:)`, `move(_:to:)`, `reset()`, and `init(from:)`, with each enclosing type before it, joined with `.`, so that two types in one file with the same method get different rows. A top-level function has no type prefix, and a nested function also names its outer function, such as `Chart.path(in:).point(_:_:)`. The name is read from the declaration at the line that the tool reports.

When two declarations in one file give the same `Where` at the head or at the base, such as a `static` and an instance method with the same labels, or two overloads that differ only in their parameter types, each of them is named by its line at the head instead, as `<path>:<line>`. The report finds its `Base` through the diff: it maps the head line to the base line with the hunks of `git diff <merge base>`, so a function that only shifted keeps its base value, and a function whose first line the PR adds has `—`.

SwiftLint's `cyclomatic_complexity` measures functions and initializers only, so `complexity` and `crap` do not measure computed properties, such as a SwiftUI `body`, or subscripts.

`crap` skips the test targets (`Tests/`, `*Tests/`, and `UITests/`). On Linux, only the package command of `crap` runs, so `crap` skips every target that is not a local Swift package there. `duplication` skips the test targets. Every metric skips `.build/`, `DerivedData/`, and a generated `*.xcodeproj`.

SwiftLint is a release binary at an exact version, which the project installs in its verify skill and CI. It is not a package dependency of the app.

## Sources

- Swift API Design Guidelines: [API Design Guidelines](https://www.swift.org/documentation/api-design-guidelines/)
- Swift Error Handling: [Error Handling](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/errorhandling/)
- Swift Access Control: [Access Control](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/accesscontrol/)
- Swift Concurrency: [Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/)
- Swift 6 migration guide: [Migrating to Swift 6](https://www.swift.org/migration/documentation/migrationguide/)
- Swift Package Manager: [Package Manager](https://www.swift.org/documentation/package-manager/)
- SE-0413: [Typed throws](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0413-typed-throws.md)
- Swift MainActor: [MainActor](https://developer.apple.com/documentation/swift/mainactor)
- Swift Clock: [Clock](https://developer.apple.com/documentation/swift/clock)
- Swift CancellationError: [CancellationError](https://developer.apple.com/documentation/swift/cancellationerror)
- Swift Testing: [Swift Testing](https://developer.apple.com/documentation/testing)
- Migrating from XCTest: [Migrating a test from XCTest](https://developer.apple.com/documentation/testing/migratingfromxctest)
- XCUIApplication: [XCUIApplication](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication)
- SwiftUI Managing model data: [Managing model data in your app](https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app)
- SwiftUI Observation migration: [Migrating from the Observable Object protocol to the Observable macro](https://developer.apple.com/documentation/swiftui/migrating-from-the-observable-object-protocol-to-the-observable-macro)
- SwiftUI EnvironmentValues: [EnvironmentValues](https://developer.apple.com/documentation/swiftui/environmentvalues)
- SwiftData syncing: [Syncing model data across a person's devices](https://developer.apple.com/documentation/swiftdata/syncing-model-data-across-a-persons-devices)
- Core Data sharing: [Sharing Core Data objects between iCloud users](https://developer.apple.com/documentation/coredata/sharing-core-data-objects-between-icloud-users)
- CloudKit schema deploy: [Deploying an iCloud container's schema](https://developer.apple.com/documentation/cloudkit/deploying-an-icloud-container-s-schema)
- Codable: [Encoding and decoding custom types](https://developer.apple.com/documentation/foundation/encoding-and-decoding-custom-types)
- Logger: [Logger](https://developer.apple.com/documentation/os/logger)
- Generating log messages: [Generating log messages from your code](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code)
- HIG Alerts: [Alerts](https://developer.apple.com/design/human-interface-guidelines/alerts)
- Apple Developer Documentation: [Apple Developer Documentation](https://developer.apple.com/documentation)
- Xcode code coverage: [Determining how much code your tests cover](https://developer.apple.com/documentation/xcode/determining-how-much-code-your-tests-cover)
- swift-format: [swift-format](https://github.com/swiftlang/swift-format)
- XcodeGen: [XcodeGen](https://github.com/yonaskolb/XcodeGen)
- SwiftLint cyclomatic_complexity: [Cyclomatic Complexity](https://realm.github.io/SwiftLint/cyclomatic_complexity.html)
- SwiftLint cyclomatic_complexity source, 0.65.1: [CyclomaticComplexityRule.swift](https://github.com/realm/SwiftLint/blob/0.65.1/Source/SwiftLintBuiltInRules/Rules/Metrics/CyclomaticComplexityRule.swift)
- SwiftLint configuration (`only_rules`): [SwiftLint](https://realm.github.io/SwiftLint/index.html)
- llvm-cov: [llvm-cov - emit coverage information](https://llvm.org/docs/CommandGuide/llvm-cov.html)
- jscpd: [jscpd](https://github.com/kucherenko/jscpd)
- Ousterhout: [A Philosophy of Software Design](https://web.stanford.edu/~ouster/cgi-bin/book.php)
