PHOTOS ?= data/sample
EXEC = docker compose exec node0

up:        
	docker compose up -d --build

serial:    
	$(EXEC) python src/serial/run_serial.py $(PHOTOS)

run:       
	$(EXEC) python src/distributed/run_distributed.py $(PHOTOS) --workers 6

test:      
	$(EXEC) python tests/test_distance.py
	$(EXEC) python tests/test_tiles.py
	$(EXEC) python tests/test_correctness.py $(PHOTOS)

bench:     
	$(EXEC) bash benchmarks/run_benchmarks.sh $(PHOTOS)

down:      
	docker compose down

.PHONY: up serial run test bench down
