.PHONY: install test lint typecheck doctor validate replay backtest gate-good gate-warning gate-blocked

install:
	python -m pip install -e ".[dev]"

test:
	pytest

lint:
	ruff check .

typecheck:
	mypy src

doctor:
	python -m market_copilot.cli doctor

validate:
	python -m market_copilot.cli validate-data data/sample/win_5m_sample.csv

replay:
	python -m market_copilot.cli replay --config configs/win_5m.yaml --output reports/runs

backtest:
	python -m market_copilot.cli backtest --config configs/win_5m.yaml

import-profit:
	python -m market_copilot.cli import-data --input data/sample/formats/profit_like_win_5m.csv --output data/imported/win_5m_profit.csv --format profit --symbol WIN --timeframe 5m --timezone America/Sao_Paulo

audit-profit:
	python -m market_copilot.cli audit-data --input data/imported/win_5m_profit.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --output reports/data_quality/win_5m_quality.json

list-datasets:
	python -m market_copilot.cli list-datasets

gate-good:
	python -m market_copilot.cli gate-data --input data/sample/formats/generic_win_5m.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo

gate-warning:
	python -m market_copilot.cli gate-data --input data/sample/bad/win_5m_gap_warning.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo

gate-blocked:
	python -m market_copilot.cli gate-data --input data/sample/bad/win_5m_invalid_ohlc.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo
