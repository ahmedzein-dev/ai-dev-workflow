## 1. Requirements

- **FR-48:** The final report rates design, usability, functionality, stability and overall on the review's scale,
  each with the evidence it rests on; the target is 9/10 overall and the report states the real result, met or not.
  A rating is never a substitute for the acceptance criteria or for the release gate of FR-50.
- **FR-49:** Documentation is updated: README (FlutterOps section, install), `docs/roadmap-status.md`,
  `HANDOFF-FLUTTEROPS.md`, `docs/compat-changes.md` (every engine/CLI change with before/after), `docs/distribution.md`.
- **FR-50:** Release gate. `report.md` lists each condition below as Met or Not met with its evidence; a release is
  "Ready to publish" only when **all** are Met, otherwise "Not ready to publish", and in both cases publication waits
  for the owner's explicit approval:
  1. no open Critical or High finding (review issues and audit findings);
  2. matrix rows 16, 17, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 49, 50 and 56 Passed, and no row Failed;
  3. every required workflow check passes on the release commit;
  4. the H-1 fix result and a valid APK for both test projects (FR-33);
  5. AC-33 … AC-36 Passed (packaging, entitlements, smoke test, content audit, checksum), and AC-42, AC-43, AC-47 … AC-51 Passed: the signature verifies, the embedded libraries and the Ruby sidecar run outside the development environment (empty `HOME`, minimal `PATH`, no repository access), and the library-validation experiment is recorded;
  6. the clean-environment install (AC-37) Passed as reported by the owner — Not Verified blocks publication;
  7. the release documentation meets AC-38 and states only verified platforms (FR-41);
  8. (v4) AC-58 … AC-60 and AC-62 … AC-67 Passed: operation state, the upload question, settings and localization;
  9. (v5) AC-68 Passed: the owner's review of the Arabic wording, as the owner reports it — Not Verified blocks
     publication.
- **FR-51:** The app's sidecar start, toolkit check and prerequisites follow K-13. Before an Xcode project edit and in
  `TCH-05` the app proves the runtime by loading `xcodeproj` with it; when `/usr/bin/ruby` is missing or the load fails,
  it says so in plain words ("FlutterOps edits the Xcode project with macOS's own Ruby (/usr/bin/ruby), which is
  missing / cannot run it"), shows the Ruby version and error under "Technical details", changes nothing in the Xcode
  project and keeps today's manual-steps fallback. It never tells an app user to run `bundle install`.
