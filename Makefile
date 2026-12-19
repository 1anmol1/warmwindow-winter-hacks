build-QueueFunction:
	cp -R app "$(ARTIFACTS_DIR)/app"
	mkdir -p "$(ARTIFACTS_DIR)/frontend"
	cp -R frontend/dist "$(ARTIFACTS_DIR)/frontend/dist"
	python3 -m pip install -r requirements-lambda.txt -t "$(ARTIFACTS_DIR)" --upgrade --quiet

build-SweepFunction:
	cp -R app "$(ARTIFACTS_DIR)/app"
	python3 -m pip install -r requirements-lambda.txt -t "$(ARTIFACTS_DIR)" --upgrade --quiet
