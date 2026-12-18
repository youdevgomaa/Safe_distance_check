# Short commands for everything. Run them from the repo root, on your laptop.
PHOTOS ?= data/sample
EXEC = docker compose exec node0

up:        ## start the 3-node cluster (and the website on http://localhost:8000)
	docker compose up -d --build

serial:    ## E1: plain one-process version (no Ray)
	$(EXEC) python src/serial/run_serial.py $(PHOTOS)

run:       ## distributed version on all 6 workers
	$(EXEC) python src/distributed/run_distributed.py $(PHOTOS) --workers 6

test:      ## unit tests + E2 correctness check (serial == distributed)
	$(EXEC) python tests/test_distance.py
	$(EXEC) python tests/test_tiles.py
	$(EXEC) python tests/test_correctness.py $(PHOTOS)

bench:     ## E3 + E4: 1, 2, 4, 6 workers x 3 runs -> results.csv + docs/speedup.png
	$(EXEC) bash benchmarks/run_benchmarks.sh $(PHOTOS)

down:      ## stop the cluster
	docker compose down

.PHONY: up serial run test bench down
