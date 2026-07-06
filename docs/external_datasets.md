# External Datasets

Esta fase adiciona uma camada opcional para validar o pipeline sem MetaTrader,
Profit ou CSV manual criado do zero. Ela nao implementa IA real, corretora real
ou execucao real.

## Ideia

WIN intraday gratuito, limpo e facilmente redistribuivel e dificil. O caminho
mais realista sem Profit/MT5 costuma ser baixar datasets publicos ou
semipublicos, normalizar para o contrato interno e deixar o Data Quality Gate
decidir se replay/backtest podem rodar.

O contrato interno continua sendo:

```text
timestamp,open,high,low,close,volume
```

## Perfis Disponiveis

```bash
market-copilot external list-profiles
```

- `kaggle_win_mini_index`: melhor candidato publico para WIN via Kaggle,
  requer conta/token e ainda precisa validar granularidade/colunas.
- `kaggle_ibovespa_futures`: contratos futuros de indice brasileiro, formato
  potencialmente variado.
- `kaggle_sp500_nasdaq_5m`: proxy tecnico 5m para testar pipeline, nao valida WIN.
- `histdata_fx_indices_1m`: proxy intraday 1m em formato HistData/FX, nao
  substitui B3/WIN.

## Kaggle

Kaggle e opcional. A instalacao base do projeto nao depende dele.

1. Crie uma conta Kaggle.
2. Gere o token `kaggle.json`.
3. Coloque em `~/.kaggle/kaggle.json` ou defina `KAGGLE_CONFIG_DIR`.
4. Instale o extra:

```bash
python -m pip install -e ".[kaggle]"
```

Buscar um profile:

```bash
market-copilot external fetch \
  --profile kaggle_win_mini_index \
  --output-dir data/external/raw
```

O comando apenas baixa/lista candidatos CSV. Ele nao assume que o dataset e
valido para replay/backtest.

## ZIP/CSV Manual

Se preferir baixar pelo navegador, coloque o arquivo em `data/external/manual/`
e importe:

```bash
market-copilot external import-local \
  --profile kaggle_win_mini_index \
  --input data/external/manual/mini-index-futures-win-dataset.zip \
  --output data/imported/win_kaggle.csv \
  --symbol WIN \
  --timeframe 5m \
  --timezone America/Sao_Paulo \
  --write-config configs/win_5m_kaggle.yaml
```

Se houver varios CSVs no ZIP, use `--file-pattern`:

```bash
market-copilot external import-local \
  --profile kaggle_win_mini_index \
  --input data/external/manual/dataset.zip \
  --file-pattern "*prices*.csv" \
  --output data/imported/win_kaggle.csv \
  --symbol WIN \
  --timeframe 5m
```

Se a deteccao automatica falhar, informe o formato:

```bash
market-copilot external import-local \
  --profile kaggle_win_mini_index \
  --input data/external/manual/dataset.csv \
  --format generic \
  --output data/imported/win_kaggle.csv \
  --symbol WIN \
  --timeframe 5m
```

## HistData

Formato aceito:

```text
YYYYMMDD HHMMSS;open;high;low;close;volume
```

Exemplo sem internet:

```bash
market-copilot external import-histdata \
  --input data/sample/formats/histdata_1m_sample.csv \
  --output data/imported/histdata_5m_sample.csv \
  --symbol EURUSD \
  --source-timezone America/New_York \
  --target-timezone America/Sao_Paulo \
  --resample 5m

market-copilot validate-data data/imported/histdata_5m_sample.csv
```

O resample usa OHLCV classico: `open=first`, `high=max`, `low=min`,
`close=last`, `volume=sum`, e remove o ultimo bucket incompleto quando consegue
inferir a cadencia original.

## Quality Gate

Toda importacao externa e auditada e registrada com metadata/catalogo. Replay e
backtest continuam aplicando o Data Quality Gate antes de rodar. Dados ruins
devem ser corrigidos ou usados apenas com override explicito:

```bash
market-copilot replay --dataset <dataset_id> --allow-low-quality
market-copilot replay --dataset <dataset_id> --force
```

`--allow-low-quality` libera apenas WARNING. `--force` libera casos extremos e
fica registrado no `summary.json`/`report.html`.

## Inspecao

Antes de importar, veja os CSVs encontrados:

```bash
market-copilot external inspect --path data/external/raw/kaggle_win_mini_index
```

## Limites

- Nada nesta fase faz scraping agressivo ou burla login, paywall, captcha ou termos.
- Tokens reais nunca devem entrar no repo.
- Kaggle, yfinance, HistData e proxies ajudam a testar o pipeline; eles nao
  substituem um fornecedor robusto de dado B3/WIN.
- Datasets grandes nao devem ser versionados.
