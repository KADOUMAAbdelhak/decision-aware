# Phase 6 reproduction targets. Data: see DATA.md; steps and runtimes: REPRODUCING.md.
DA ?= .venv/bin/da

.PHONY: reproduce smoke smoke-synthetic release

reproduce:        ## full pipeline, stage by stage (skips stages matching release/MANIFEST.sha256)
	$(DA) reproduce

smoke:            ## ≈ 1 h smoke subset vs stored results → docs/reports/SMOKE_REPRODUCTION.md
	$(DA) reproduce --smoke

smoke-synthetic:  ## seconds, no data (what CI runs)
	$(DA) reproduce --synthetic

release:          ## stage release/ and write MANIFEST.sha256 + SIZES.md
	$(DA) release

# Paper and manuscript targets live in a local, git-ignored paper.mk (not published).
-include paper.mk
