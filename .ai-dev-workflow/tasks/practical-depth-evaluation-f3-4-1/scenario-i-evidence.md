# Scenario I — Generic profile evaluation

The full automatic preview matched the saved JSON byte for byte. The explicit generic preview matched selection, configuration and component revisions, matches, issues and confirmation token. The owner confirmed the exact shipped generic profile for the disposable scenario-i project. The installed CLI recorded the selection and the installed confirmed_profiles resolver returned that same profile and digest.

The installed guidance under Unfamiliar domain asks the engineer to inspect public interfaces and data and translate applicable failure paths into observable checks. Applying it to the fixture exposed a gap between README.md and tiles.py. The README says an unknown category requires operator review. The current callable only returns a count of exact tile labels, so the mixed input tile, unknown, tile returns 2 without surfacing an unresolved category. The empty input returns 0.

## Engineering output — proposed acceptance check

Given a survey containing two known tiles and an unfamiliar label, report the count of two known tiles and surface an unresolved-category outcome for operator review. Clarify with the fixture owner which layer owns that outcome before specifying a new return shape. A count of two alone cannot verify the operator-review requirement. Keep the empty valid survey distinct from one containing only unresolved labels.

This is a draft requirement and evidence of an existing gap. No fixture implementation change was made. The trial verified the current count behavior. One genuine owner confirmation was observed for profile selection. Timing, comparative decision quality and production usability were outside the observations.

## Independent review

The focused read-only reviewer returned PASS for FR-2 and AC-2 on fixture commit 1e98a86faf2dad3015c382be9d7014cac223fccf. The reviewer inspected the exact preview, stored selection, shipped guidance and fixture source. The unchanged preview configuration was corroborated through the recorded byte comparison. Final candidate comparison is required before reusing these observations.
