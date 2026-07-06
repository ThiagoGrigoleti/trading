# Strategy Doctrine

## 1. Proposito

O market-copilot e um copiloto conservador de leitura de mercado para replay,
backtest e disciplina operacional. Ele nao e robo executor, nao envia ordens e
nao substitui julgamento humano.

Qualidade do sinal e mais importante que quantidade.

Nenhum sinal e melhor do que um sinal ruim.

Na duvida, WAIT.

O copiloto nao preve o futuro; ele avalia aderencia do setup ao playbook.

## 2. Filosofia central

- Price action antes de indicadores.
- Contexto antes do candle isolado.
- Regime antes do setup.
- Localizacao antes da entrada.
- Risco antes do lucro.
- Operar menos e aceitavel.
- Nao operar em chop e uma vitoria.

## 3. Hierarquia de decisao

A decisao segue esta ordem rigida:

1. Data Quality Gate
2. Session Context
3. Market Regime
4. Location
5. Allowed Setup
6. Signal Candle
7. Risk Plan
8. Decision

A decisao so pode ser:

- VALID
- WAIT
- INVALID

Cada decisao da checklist deve carregar `doctrine_setup_type`,
`doctrine_compliance`, `doctrine_violations` e `forbidden_terms_found`. O campo
legado `setup_type` continua existindo para consumidores antigos, mas a
conformidade e os relatorios usam `doctrine_setup_type`.

## 4. Nucleo Al Brooks

A doutrina usa price action estrutural como linguagem operacional. Ela nao tenta
copiar material proprietario ou transformar o projeto em curso. O objetivo e
definir como o bot deve classificar sinais.

- Tendencia: sequencia com pressao direcional suficiente para preferir trades a
  favor do movimento, especialmente apos pullbacks.
- Trading range: mercado lateral, com extremos mais importantes do que o meio.
- Pullback: pausa ou retorno contra uma tendencia, usado apenas se o contexto
  ainda favorecer a direcao original.
- Breakout: rompimento de nivel claro; precisa de fechamento convincente ou
  pressao direcional.
- Breakout pullback: teste da regiao rompida que nao anula o rompimento.
- Failed breakout: tentativa de romper nivel que falha e volta para dentro da
  faixa anterior.
- Second entry: segunda tentativa depois de um primeiro sinal/pullback falhar.
- Reversal after climax: reversao potencial depois de movimento esticado e sinal
  de rejeicao.
- Signal bar/candle de sinal: candle que mostra intencao suficiente dentro do
  contexto correto.
- Follow-through: confirmacao ou continuidade apos o sinal inicial.
- Always-in bias: contexto de leitura, nunca uma ordem automatica.

## 5. Filtro Linda Raschke / Turtle Soup

O filtro inspirado em Linda Bradford Raschke entra somente como leitura de falso
rompimento. Ele tambem pode ser descrito como false-breakout reversal filter
inspired by classic short-term trading literature.

- Nao e segunda estrategia independente.
- Nao autoriza operar contra tendencia forte sem evidencia.
- So e relevante em niveis claros e rompimentos que falham.
- Deve ser tratado como FAILED_BREAKOUT ou REVERSAL_AFTER_CLIMAX, nao como setup
  novo aleatorio.

## 6. O que o bot deve evitar

- Meio do range.
- Chop.
- Rompimento sem follow-through.
- Candle de sinal fraco.
- Entrada atrasada.
- Stop tecnico grande demais.
- Alvo sem espaco.
- Operar contra tendencia forte sem falha clara.
- Operar so porque tocou VWAP.
- Operar so porque tocou maxima/minima.
- Operar por FOMO.

## 7. Principio do WAIT

WAIT e decisao positiva, nao falha. WAIT protege o operador quando o trade nao
pertence claramente ao playbook.

WAIT deve ocorrer quando:

- contexto esta indefinido;
- mercado esta em chop;
- preco esta no meio do range;
- nao ha candle de sinal;
- risco/retorno e ruim;
- setup esta incompleto;
- ha conflito entre contexto e setup;
- qualidade do dado e ruim;
- o trade nao pertence ao playbook.

Na pratica, WAIT deve aparecer como `doctrine_setup_type=NO_TRADE`. Isso e
comportamento desejado, nao um erro de estrategia.

## 8. Metricas de qualidade

Antes de lucro, medir:

- doctrine_compliance_rate
- invalid_setup_rate
- overtrade_rate
- chop_trade_rate
- middle_of_range_trade_rate
- weak_signal_trade_rate
- risk_reward_violation_rate
- wait_rate
- valid_signal_rate
- setup_distribution
- doctrine_setup_distribution
- forbidden_terms_count

Depois, e so depois:

- win_rate
- profit_factor
- net_result
- max_drawdown
