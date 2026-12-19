PIP_LINUX_ARM64 := python3 -m pip install \
	--platform manylinux2014_aarch64 \
	--platform manylinux_2_17_aarch64 \
	--platform manylinux_2_28_aarch64 \
	--implementation cp \
	--python-version 3.13 \
	--abi cp313 \
	--only-binary=:all: \
	--upgrade --quiet

build-QueueFunction:
	cp -R app "$(ARTIFACTS_DIR)/app"
	mkdir -p "$(ARTIFACTS_DIR)/frontend"
	cp -R frontend/dist "$(ARTIFACTS_DIR)/frontend/dist"
	$(PIP_LINUX_ARM64) -r requirements-lambda.txt -t "$(ARTIFACTS_DIR)"

build-SweepFunction:
	cp -R app "$(ARTIFACTS_DIR)/app"
	$(PIP_LINUX_ARM64) -r requirements-lambda.txt -t "$(ARTIFACTS_DIR)"
