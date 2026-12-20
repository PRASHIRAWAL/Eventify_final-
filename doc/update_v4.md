# V4 internal release notes

V4 extends the V3 application at 182e35c. The current schema is 9. The four role portals, independent tools, legacy date clients, existing student workflows, previously generated documents and original reports remain supported. Current event time entry uses IST and new timed requests. Monitoring and review controls stay in the existing event and performance sections.

Read [features](features_v4.md), [upgrade and recovery](deployment.md), [test evidence](testing.md), [methods](algorithms.md), and [security limits](security.md). The private source archive records its exact Git commit, locked dependency versions and file digests in manifest.json. Run `python scripts/release.py` in a clean committed Git checkout to reproduce it under generated/releases. The builder requires Git. Extracted packages can run without Git.

## Open decisions

1. Confirm owners, contributions, institution policy, license, native library notices, brand and font provenance before redistribution.
2. Choose operating hours and approve the illustrative weights, response thresholds, privacy, log retention and handover policy.
3. Rehearse the target installation's migration. Verify HTTPS, proxy and backup settings, expected volume, accessibility with assistive technology and independent security review before public deployment.

The release contains no live data, legacy pickles, model weights, sample private records, email integration, filing material or new staffing workflow.
