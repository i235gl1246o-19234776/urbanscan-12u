CXX ?= g++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -I firmware/include
PYTHON ?= python3
BUILD := build

CORE := firmware/src/types.cpp firmware/src/crc16.cpp firmware/src/frame.cpp \
        firmware/src/power.cpp firmware/src/adcs.cpp firmware/src/payload.cpp \
        firmware/src/flight_computer.cpp

.PHONY: all test run analysis gs ml clean

all: $(BUILD)/simulator $(BUILD)/tests

$(BUILD)/simulator: $(CORE) firmware/src/simulator.cpp
	@mkdir -p $(BUILD)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(BUILD)/tests: $(CORE) firmware/tests/test_main.cpp
	@mkdir -p $(BUILD)
	$(CXX) $(CXXFLAGS) $^ -o $@

run: $(BUILD)/simulator
	./$(BUILD)/simulator

test: all
	./$(BUILD)/tests
	./$(BUILD)/simulator
	PYTHONPATH=analysis:groundstation:ml $(PYTHON) -m unittest discover -s analysis/tests
	PYTHONPATH=analysis:groundstation:ml $(PYTHON) -m unittest discover -s groundstation/tests
	PYTHONPATH=analysis:groundstation:ml $(PYTHON) -m unittest discover -s ml/tests
	PYTHONPATH=analysis:groundstation $(PYTHON) -m urbanscan_gs.cli decode --input $(BUILD)/radio.bin --out-dir $(BUILD)/gs --compare $(BUILD)/source_image.pgm
	PYTHONPATH=analysis:groundstation $(PYTHON) -m urbanscan_analysis.cli report

ml:
	PYTHONPATH=ml $(PYTHON) -m urbanscan_ml.cli demo --out-dir $(BUILD)/ml/demo

analysis:
	PYTHONPATH=analysis:groundstation $(PYTHON) -m urbanscan_analysis.cli report

gs:
	PYTHONPATH=analysis:groundstation $(PYTHON) -m urbanscan_gs.cli decode --input $(BUILD)/radio.bin --out-dir $(BUILD)/gs --compare $(BUILD)/source_image.pgm

clean:
	rm -rf $(BUILD)
