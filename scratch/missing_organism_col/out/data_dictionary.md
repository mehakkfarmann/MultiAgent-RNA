# Metadata Data Dictionary (v0.1)

| Column | Level | Allowed values |
|---|---|---|
| `sample_id` | required | free text |
| `condition` | required | free text |
| `biological_replicate_id` | required | free text |
| `organism` | required | free text |
| `genome` | required | free text |
| `library_layout` | required | paired, single |
| `strandedness` | required | forward, reverse, unknown, unstranded |
| `batch` | recommended | free text |
| `subject_id` | recommended | free text |
| `tissue` | recommended | free text |
| `sex` | recommended | free text |

Extra columns are allowed and preserved. Unknown values must be confirmed by the user; they are never invented.
