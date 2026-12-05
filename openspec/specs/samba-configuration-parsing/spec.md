# samba-configuration-parsing Specification

## Purpose

Defines how the managed Samba include file is read into share definitions and
rewritten in a canonical form, including case handling, aliases, and preserved
unknown options.

## Requirements

### Requirement: Case-insensitive section names

The system SHALL treat section names as case-insensitive. Sections that differ
only by letter case MUST be merged into one share, keeping the first spelling
and letting later values win. When the file is rewritten, only one section SHALL
remain per share.

#### Scenario: Duplicate sections differ by case

- **WHEN** the include file contains `[Data]` and `[data]` with different settings
- **THEN** they are read as one share named `Data` whose later values override earlier ones

#### Scenario: Rewrite collapses duplicates

- **WHEN** a file containing case-variant duplicate sections is parsed and serialized again
- **THEN** the output contains exactly one section for that share

### Requirement: Case-insensitive parameter names

The system SHALL treat parameter names as case-insensitive and SHALL collapse
repeated internal whitespace. For example, `Read Only`, `read only`, and
`read   only` MUST address the same setting, with the last value in a section
winning.

#### Scenario: Mixed-case parameters

- **WHEN** a section uses `Path`, `Comment`, and `Read Only`
- **THEN** the values are read as the standard path, comment, and read-only settings

#### Scenario: Repeated parameter

- **WHEN** a section defines the same parameter more than once
- **THEN** the last value is used

### Requirement: Documented option aliases

The system SHALL map documented Samba synonyms to their canonical option:
`browsable` to `browseable`, `public` to `guest ok`, and `writeable`, `writable`,
or `write ok` to the inverse of `read only`. Alias handling SHALL apply to
parsing and SHALL produce canonical names on rewrite.

#### Scenario: `public` enables guest access

- **WHEN** a section contains `public = yes`
- **THEN** the parsed share has guest access enabled

#### Scenario: `writeable` inverts read-only

- **WHEN** a section contains `writeable = yes`
- **THEN** the parsed share is writable (`read only = no`)

#### Scenario: `browsable` is canonicalized

- **WHEN** a section contains `browsable = no`
- **THEN** the parsed share is not browseable and a rewrite emits `browseable = no`

### Requirement: Non-share sections are skipped

The system SHALL skip the reserved sections `global`, `homes`, and `printers`.
It SHALL also skip any section that has no `path` value. Skipped sections MUST
NOT appear in the share list and MUST NOT be written back.

#### Scenario: Global section ignored

- **WHEN** the include file contains a `[global]` section
- **THEN** its parameters are not exposed as a share

#### Scenario: Section without a path

- **WHEN** a section defines a comment or other options but no `path`
- **THEN** the section is omitted from the share list

### Requirement: Boolean parsing and formatting

The system SHALL treat `yes`, `true`, and `1` as true and every other value as
false when reading boolean settings. When writing, it SHALL emit `yes` for true
and `no` for false.

#### Scenario: Accepted true values

- **WHEN** `guest ok` is set to `yes`, `true`, or `1`
- **THEN** guest access is enabled

#### Scenario: Other values are false

- **WHEN** `read only` is set to `no`, `false`, `0`, or an unrecognized value
- **THEN** the share is writable

### Requirement: Canonical serialization

The system SHALL rewrite the managed include file with a fixed header, one
section per share, and a stable field order: path, comment, read only,
browseable, guest ok, optional valid users, optional write list, then additional
options sorted by name. Comments and original whitespace or formatting SHALL NOT
be preserved.

#### Scenario: Stable field order

- **WHEN** a share is written to the include file
- **THEN** its standard fields appear in the canonical order and use four-space indentation

#### Scenario: Formatting is not preserved

- **WHEN** a hand-edited include file is rewritten
- **THEN** comments and custom spacing from the original file are gone

#### Scenario: Empty optional lists omitted

- **WHEN** a share has no valid users and no write list
- **THEN** neither directive is written

### Requirement: Unknown options are preserved

The system SHALL retain parameters it does not model as additional share options.
These options SHALL survive a parse-and-rewrite cycle and SHALL be written after
the standard fields. Options with an empty value SHALL be omitted from output.

#### Scenario: Custom option survives

- **WHEN** a share defines `veto files = /tmp/*`
- **THEN** it is stored as an additional option and written back with the share

#### Scenario: Unknown option removed from the model

- **WHEN** a share's additional options no longer include a previously stored custom option
- **THEN** that option is absent from the rewritten section

### Requirement: Round-trip stability

Parsing a canonically serialized share and serializing it again SHALL produce
equivalent share definitions for the modeled fields and additional options.

#### Scenario: Serialize then parse

- **WHEN** a share with standard and additional options is serialized and parsed back
- **THEN** name, path, comment, booleans, access lists, and additional options match the original
