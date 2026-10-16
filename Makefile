.PHONY: report test sql
report:   ## simulate -> SQL -> stats -> reports/insights.md, bazaar_kpis.xlsx, figures
	docker compose run --rm --build report
test:
	docker compose build report && docker compose run --rm tests
sql:      ## explore the warehouse (needs the duckdb CLI)
	duckdb data/bazaar.duckdb
