.PHONY: run install

install:
	python3 -m venv venv
	venv/bin/pip install -r requirements.txt

run:
	cd apartments_finder && ../venv/bin/python main.py
