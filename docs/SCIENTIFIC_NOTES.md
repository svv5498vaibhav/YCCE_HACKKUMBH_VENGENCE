# Scientific notes

A project represents a study. The species count uses distinct nonempty labels after trimming and case folding. Synonyms and common names may inflate this number. Taxonomic reconciliation requires a curated reference.

A dataset records the supplied filename, declared source, extension-derived format, byte count, SHA-256 digest, storage key and UTC creation time. The checksum covers the exact uploaded bytes, including compression. It can detect a change in those bytes. It cannot establish data quality, identity of the organism or suitability for an analysis.

The job model records queued, running, completed, failed or cancelled status, optional dataset linkage, timing and errors. Runs link to a job, tool and version, parameters and a JSON provenance record. Future producers should record input identifiers and digests, reference releases, software environment, random seeds where applicable, and assumptions. Results link to a run and record artifact metadata. Producers must verify that every input belongs to the project.

No scientific inference is performed. Before using downstream outputs for conservation decisions, require documented validation, appropriate review and explicit uncertainty reporting.
