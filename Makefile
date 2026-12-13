# Phase 6 reproduction targets. Data: see DATA.md; steps and runtimes: REPRODUCING.md.
DA ?= .venv/bin/da

.PHONY: reproduce smoke smoke-synthetic paper release check paper-pdf paper-pdf-anon closer-pdf closer-pdf-anon aina-pdf aina-pdf-anon

reproduce:        ## full pipeline, stage by stage (skips stages matching release/MANIFEST.sha256)
	$(DA) reproduce

smoke:            ## ≈ 1 h smoke subset vs stored results → docs/reports/SMOKE_REPRODUCTION.md
	$(DA) reproduce --smoke

smoke-synthetic:  ## seconds, no data (what CI runs)
	$(DA) reproduce --synthetic

paper:            ## claims ledger, tables, figures and captions from the stored evaluation outputs
	$(DA) paper claims
	$(DA) paper tables
	$(DA) paper figures

check:            ## recompute everything in docs/paper and verify input hashes
	$(DA) paper check

release:          ## stage release/ and write MANIFEST.sha256 + SIZES.md
	$(DA) release

# ---- manuscript (Phase 7): tectonic, cache on the data SSD (override TECTONIC_CACHE_DIR)
TECTONIC ?= tectonic
TECTONIC_CACHE_DIR ?= /Volumes/SAMSUNG/tex-cache
export TECTONIC_CACHE_DIR

paper-pdf:
	cd paper && $(TECTONIC) --keep-logs main.tex

paper-pdf-anon:
	cd paper && $(TECTONIC) --keep-logs main-anon.tex

# ---- CLOSER manuscript (Phase 8, SCITEPRESS template)
closer-pdf:
	cd paper-closer && $(TECTONIC) --keep-logs main.tex

closer-pdf-anon:
	cd paper-closer && $(TECTONIC) --keep-logs main-anon.tex

# ---- AINA 2027 manuscript (Phase 9, Springer LNCS llncs.cls v2.25, splncs04)
aina-pdf:
	cd paper-aina && $(TECTONIC) --keep-logs main.tex

aina-pdf-anon:
	cd paper-aina && $(TECTONIC) --keep-logs main-anon.tex
