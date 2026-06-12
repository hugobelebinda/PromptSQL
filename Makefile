CC = gcc
CFLAGS = -Wall -Wextra -O3 -fPIC -shared
TARGET = src/cache/libcache.so
SRC = src/cache/engine.c src/cache/utils.c
PYTHON = .venv/bin/python

.PHONY: all build clean test

all: build

build: $(TARGET)

$(TARGET): $(SRC)
	$(CC) $(CFLAGS) $(SRC) -o $(TARGET)

clean:
	rm -f $(TARGET)
	rm -rf src/__pycache__ src/*/__pycache__
	rm -rf .pytest_cache

test: build
	$(PYTHON) -m pytest tests/ -m "not integration"
