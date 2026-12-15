.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara602 demo

grafico:
	./bin/ara602 grafico assets/grafico.svg

serve:
	./bin/ara602 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara602 grafico /tmp/grafico-602.svg
	diff assets/grafico.svg /tmp/grafico-602.svg

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
