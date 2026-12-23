.PHONY: install exemples run test lint

install:        ## Installe les dependances
	pip install -r requirements.txt && pip install pytest ruff

exemples:       ## (Re)genere le jeu de demonstration
	python scripts/generer_exemples.py

run:            ## Lance l'application sur le jeu de demonstration
	python app.py

test:
	pytest -v

lint:
	ruff check .
