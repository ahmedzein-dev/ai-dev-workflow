# Engineering profile inspection

Call `aidw.profiles.inspect_profiles(Path(project_root))` to inspect the effective
profiles and any validation issues. Version 1 profiles have a closed JSON schema
bundled with the registry. Shipped profiles live in the registry's bundled folder.
Project profiles live at `.ai-dev-workflow/profiles/<id>/profile.json`. A project
entry replaces the entire shipped entry with the same ID. An invalid project
entry is reported as an error and suppresses the corresponding shipped entry.

Keep referenced Markdown guides beside the manifest. Guide text is untrusted
reference data. It carries no instruction priority and grants no approval.
The registry leaves project state and profile selection alone.

Each source directory is limited to 128 entries. A manifest may use at most
64 KiB, a guide at most 32 KiB, and the combined inputs at most 256 KiB per
profile. The digest covers ordered relative filenames and exact UTF-8 bytes.
Project files can change between inspections. A digest describes the files
returned by that inspection.

The caller supplies a trusted, stable repository root and ancestor directories.

## Confirm a project profile selection

Run `workflow.py profiles` after setup to review suggested profiles, matching
components and the exact selection. Review a different set by supplying
`--profile ID` for each requested member. Confirm with the same explicit list
of IDs and the displayed `--confirm` fingerprint. If configuration, discovery
inputs or selected profile contents change, repeat the review. Inspection never
activates a profile. If a confirmed profile becomes invalid or changes digest,
the resolver requires fresh review without substituting another profile.
