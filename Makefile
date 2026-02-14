.PHONY: test test-stable test-all test-cov ci-probe-skipped ci-probe-deselected ci-probe-all ci-probe-report ci-probe-report-open ci-probe-report-clean-run ci-probe-report-pack ci-probe-report-pack-check clean-ci-artifacts batch-eval batch-eval-fast batch-eval-deep batch-eval-full batch-eval-dry-run

BATCH_BASE_URL ?= http://127.0.0.1:8000
BATCH_OUT_DIR ?= docs
BATCH_DELAY ?= 1.2
BATCH_RETRIES ?= 1

test: test-stable

test-stable:
	./scripts/test_all.sh stable

test-all:
	./scripts/test_all.sh all

test-cov:
	WITH_COV=1 ./scripts/test_all.sh stable

batch-eval:
	python scripts/batch_search_eval.py \
	  --base-url $(BATCH_BASE_URL) \
	  --out-dir $(BATCH_OUT_DIR) \
	  --delay $(BATCH_DELAY) \
	  --max-retries $(BATCH_RETRIES)

batch-eval-fast:
	python scripts/batch_search_eval.py \
	  --base-url $(BATCH_BASE_URL) \
	  --out-dir $(BATCH_OUT_DIR) \
	  --delay $(BATCH_DELAY) \
	  --max-retries $(BATCH_RETRIES) \
	  --override-mode fast

batch-eval-deep:
	python scripts/batch_search_eval.py \
	  --base-url $(BATCH_BASE_URL) \
	  --out-dir $(BATCH_OUT_DIR) \
	  --delay $(BATCH_DELAY) \
	  --max-retries $(BATCH_RETRIES) \
	  --override-mode deep

batch-eval-full:
	python scripts/batch_search_eval.py \
	  --base-url $(BATCH_BASE_URL) \
	  --out-dir $(BATCH_OUT_DIR) \
	  --delay $(BATCH_DELAY) \
	  --max-retries $(BATCH_RETRIES) \
	  --override-mode full

batch-eval-dry-run:
	python scripts/batch_search_eval.py --dry-run

ci-probe-skipped:
	@set +e; \
	./scripts/dev_integration.sh ci stable --fail-on-skipped --strict-exit-code 77 --inject-skipped-probe; \
	code=$$?; \
	echo "ci-probe-skipped exit=$$code"; \
	if [ "$$code" -ne 77 ]; then exit 1; fi; \
	cp .run/ci_summary.json .run/ci_probe_skipped_summary.json

ci-probe-deselected:
	@set +e; \
	./scripts/dev_integration.sh ci stable --fail-on-deselected --strict-exit-code 66 --inject-deselected-probe; \
	code=$$?; \
	echo "ci-probe-deselected exit=$$code"; \
	if [ "$$code" -ne 66 ]; then exit 1; fi; \
	cp .run/ci_summary.json .run/ci_probe_deselected_summary.json

ci-probe-all: ci-probe-skipped ci-probe-deselected
	@echo "ci-probe-all done"

ci-probe-report: ci-probe-all
	./scripts/generate_ci_probe_report.py \
	  --skipped .run/ci_probe_skipped_summary.json \
	  --deselected .run/ci_probe_deselected_summary.json \
	  --output docs/ci-probe-report-latest.md \
	  --archive-dir docs/ci-probe-reports \
	  --history-index docs/ci-probe-reports/index.md \
	  --max-history 3

ci-probe-report-open: ci-probe-report
	@report="docs/ci-probe-report-latest.md"; \
	echo "ci-probe-report-open: $$report"; \
	if command -v xdg-open >/dev/null 2>&1; then \
	  nohup xdg-open "$$report" >/dev/null 2>&1 || true; \
	elif command -v open >/dev/null 2>&1; then \
	  nohup open "$$report" >/dev/null 2>&1 || true; \
	elif command -v wslview >/dev/null 2>&1; then \
	  nohup wslview "$$report" >/dev/null 2>&1 || true; \
	else \
	  echo "No system opener found. Please open manually: $$report"; \
	fi

ci-probe-report-clean-run:
	$(MAKE) clean-ci-artifacts
	$(MAKE) ci-probe-report-open

ci-probe-report-pack: ci-probe-report
	@stamp=$$(date +%Y%m%d_%H%M%S); \
	pkg_dir="docs/ci-probe-packages"; \
	pkg="$$pkg_dir/ci-probe-pack-$$stamp.tar.gz"; \
	mkdir -p "$$pkg_dir"; \
	tar -czf "$$pkg" \
	  docs/ci-probe-report-latest.md \
	  docs/ci-probe-reports/index.md \
	  .run/ci_probe_skipped_summary.json \
	  .run/ci_probe_deselected_summary.json; \
	echo "ci-probe-report-pack: $$pkg"

ci-probe-report-pack-check: ci-probe-report-pack
	@latest_pack=$$(ls -1t docs/ci-probe-packages/ci-probe-pack-*.tar.gz | head -n 1); \
	echo "ci-probe-report-pack-check: $$latest_pack"; \
	required_files="docs/ci-probe-report-latest.md docs/ci-probe-reports/index.md .run/ci_probe_skipped_summary.json .run/ci_probe_deselected_summary.json"; \
	for file in $$required_files; do \
	  if ! tar -tzf "$$latest_pack" | grep -Fx "$$file" >/dev/null; then \
	    echo "ci-probe-report-pack-check: missing $$file"; \
	    exit 1; \
	  fi; \
	done; \
	echo "ci-probe-report-pack-check: PASS"

clean-ci-artifacts:
	rm -f backend/.run/ci_skip_*.json .run/strict_skip_probe_*.py .run/strict_deselected_probe_*.py .run/ci_probe_*_summary.json docs/ci-probe-report-latest.md docs/ci-probe-reports/ci-probe-report-*.md docs/ci-probe-reports/index.md docs/ci-probe-packages/ci-probe-pack-*.tar.gz
