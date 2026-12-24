# mobile-monorepo scenario

A product with a native iOS app, a native Android app, and a backend of one or more services, all in one repository. The apps share no code.

## Parts

| Folder | Part | Platforms |
|---|---|---|
| `ios/` | `ios` | ios |
| `android/` | `android` | android |
| `services/<name>/` | `<name>`, one part per service | none |

The row for a product with one service is `` | Parts | `ios/` → `ios` (ios), `android/` → `android` (android), `services/api/` → `api` | ``.

- **New service.** A ticket that adds a service adds its folder under `services/` and its pair in the `Parts` row, in the same pull request. It also adds the service's CI jobs, as **CI** below says.
- **One backend language.** All services use the same language, unless a ticket says why its service needs another one.

## Order

- **Leading part:** `ios`. **Following part:** `android`. A standing note in `.claude/craft.md` can name `android` as the leading part. Then `ios` is the following part, and each rule in this file that names one of the two apps holds for the other one.
- **First: the services and iOS.** They run in parallel where neither needs the other. An iOS ticket is blocked by a service ticket only when it consumes what that ticket produces.
- **Then: the owner's OK.** The Android tickets of a milestone wait for the owner's OK on that milestone. The tickets to try are its iOS tickets and its service tickets.
- **Last: Android.** The Android tickets start after the OK.
- **Design.** The Android screens are designed at the plan, in the same rounds as the iOS screens.

## Setup

### The API

- **One definition.** The API has one definition in the repo, such as an OpenAPI file in `api/`. It sits outside the folder of every part, so it is a shared path. The services and both apps follow it. Settle the format, and what each part generates from it.
- **Versions in use.** An app on a phone keeps calling the API after the next release. A file next to the definition lists the app versions in use, each with the release tag that holds its API definition. A release adds its version. Settle when a version leaves the list.
- **Breaking change check.** A required CI check compares the definition with the one at the tag of each version in use. It fails on a change that breaks one of them. While the list is empty, it passes. Settle the tool, such as oasdiff for OpenAPI.

### CI

- **One workflow, with jobs per part.** Each service has its own jobs with fixed names, so each required check keeps its name.
- **The first job finds the changed parts.** It runs one script in the repo that reads the `Parts` row and the changed files. A change to a shared path counts as a change to every part. On a pull request, the script compares with the base branch. On a push to the base branch, it compares with the commit before the push.
- **Skip with a job condition.** A job with nothing to do skips with `if:` on the job. GitHub reports such a job as passed. Never use a path filter on the workflow: a workflow that a filter skips reports no result, and its required checks block the pull request.
- **The first job is a required check too.** A job that needs a failed job is skipped, and a skipped job counts as passed. Without this check, a pull request could merge with nothing tested.
- **A job reads only its part.** A job of a part reads only the folder of that part and shared paths. `craft merge` relies on this rule when it skips a base merge (`docs/adr/0024` in the craft repo).
- **Runs on the base branch.** The workflow also runs on each push to the base branch, with the same script. A newer push does not cancel a run there, because each run tests only the parts of its own push.
- **Jobs that read two parts.** Such a job, such as an app test against the real service, runs on each push to the base branch, whatever changed.
- **Up-to-date branches.** The branch protection rule that asks for an up-to-date branch before a merge stays off. `craft merge` decides when a base merge is needed.

### The app checks

| Part | In a cloud session | In CI |
|---|---|---|
| A service | Start it with its backing services. Then call each route that changed. | Lint, type check, and tests through its routes. |
| iOS | Lint, and the tests of the packages that build on Linux. A cloud agent has no iOS simulator. | A build on a macOS runner, and UI tests in a simulator that save a screenshot of each screen. |
| Android | Lint, build, and unit tests, when the cloud environment has the Android SDK. | UI tests in an emulator that save a screenshot of each screen. |

- **Both apps prove their screens in CI.** The app driver skill downloads the screenshots from the CI run of the pull request's head.
- **Test data.** The UI tests of an app run on test data that follows the API definition, not on a real service. So they read only their own part and shared paths.
- **Only the changed parts.** The verify skill and the app driver skill run only the parts that changed. They use the same script as the first CI job.
- **Runner cost.** macOS runners cost more than Linux runners in a private repository. Read the current price. Then settle it with the owner.

## Build

A run on a ticket of the following part first reads the tickets that its `Example:` line links. So a run on an Android ticket first reads the iOS tickets, and with Android as the leading part, a run on an iOS ticket first reads the Android tickets. For each one, it reads:

- the pull request, with its description and its diff;
- the tests, which name the behavior that the following part must have too;
- the screenshots.

The following part gets the same behavior, states, and copy, in the conventions of its own platform. The gallery page of the ticket decides how a screen looks.

## Try it

**In a simulator on the Mac**, as soon as the pull requests are merged:

1. Pull the base branch.
2. Start each service that the feature uses, with the command in the project's `CLAUDE.md`.
3. Open the Xcode project in `ios/`. When the project generates it, run the command in `CLAUDE.md` first.
4. Pick an iPhone simulator.
5. Run the app.

**On a phone**, only when the project has a release workflow for the app:

1. Start that workflow on the base branch, as the project's `CLAUDE.md` describes.
2. Install the build from TestFlight.

Without a release workflow, say that there is no phone build yet.

When Android is the leading part, use Android Studio and an emulator in place of Xcode and the simulator, and the test track of the release workflow in place of TestFlight.
