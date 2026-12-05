IMAGE=voiceaudit

.PHONY: run local test bench

run:
	docker build -t $(IMAGE) .
	docker run --rm -v "$(CURDIR)/out:/app/out" $(IMAGE)

local:
	PYTHONPATH=src python3 -m voiceaudit demo

test:
	python3 -m pytest -q

bench:
	PYTHONPATH=src python3 -m voiceaudit bench
