# Setup Definitions

O bot so pode usar os setup types listados aqui. Qualquer coisa fora desta lista
deve virar NO_TRADE ou falhar na compliance.

A checklist emite `doctrine_setup_type` nativamente usando estes nomes. O campo
legado `setup_type` continua existindo para compatibilidade com CSVs, JSONL e
testes antigos; por exemplo, `setup_type=BREAKOUT` pode aparecer junto de
`doctrine_setup_type=BREAKOUT_WITH_FOLLOW_THROUGH`.

## TREND_PULLBACK

Descricao: trade a favor de uma tendencia clara depois de pullback controlado.

Contexto necessario: TREND_UP para LONG ou TREND_DOWN para SHORT.

Condicoes minimas: pullback contra a tendencia, candle de sinal a favor da
tendencia, localizacao fora do meio do range, stop tecnico aceitavel e RR minimo.

Candle de sinal aceitavel: candle com corpo direcional, fechamento favoravel e
rejeicao da tentativa contra a tendencia.

Invalidacao: regime deixa de ser tendencia, candle fraco, stop grande demais,
risco/retorno insuficiente ou localizacao ruim.

Quando virar WAIT: pullback incompleto, candle de sinal ausente, entrada tardia
ou contexto conflitante.

Quando virar INVALID: setup fora de tendencia, trade no meio do range, risco fora
do plano ou dado bloqueado pelo gate.

Campos de MarketContext relevantes: session_behavior, is_middle_of_range, vwap,
previous_day_high, previous_day_low, current_day_high_so_far,
current_day_low_so_far.

Exemplos de reasons permitidas: trend pullback aligned with context; signal
candle supports the trend; risk/reward meets minimum.

## SECOND_ENTRY

Descricao: segunda tentativa apos um primeiro sinal ou pullback falhar.

Status de implementacao: suportado pela doutrina, mas ainda nao emitido pela
checklist. Se a segunda entrada nao for detectada de forma robusta, a decisao
deve ficar como WAIT/NO_TRADE.

Contexto necessario: tendencia clara ou extremo de range limpo.

Condicoes minimas: primeira tentativa reconhecivel falhou, segunda tentativa
ocorre em local aceitavel e o mercado nao esta em chop.

Candle de sinal aceitavel: candle direcional que rejeita a falha anterior sem
perseguir preco.

Invalidacao: chop, ausencia de primeira falha clara, entrada atrasada ou range
estreito demais.

Quando virar WAIT: sequencia ambigua, sinal ainda formando ou risco largo.

Quando virar INVALID: usado como desculpa para perseguir preco ou operar contra
contexto.

Campos de MarketContext relevantes: session_behavior, session_phase,
is_middle_of_range, range_position, vwap.

Exemplos de reasons permitidas: second entry after failed first attempt; signal
candle confirms second attempt.

## BREAKOUT_WITH_FOLLOW_THROUGH

Descricao: rompimento de nivel claro com aceitacao ou pressao direcional.

Contexto necessario: nivel claro e regime com energia direcional suficiente.

Condicoes minimas: fechamento convincente alem do nivel, follow-through ou forte
pressao direcional, espaco ate alvo.

Candle de sinal aceitavel: candle fecha alem do nivel, com corpo forte e pouca
rejeicao contra a direcao.

Invalidacao: mero toque no nivel, fechamento fraco, volta imediata para dentro
ou falta de espaco.

Quando virar WAIT: follow-through ainda nao apareceu ou rompimento esta
esticado.

Quando virar INVALID: rompimento falhou, sinal e fraco ou risco/retorno nao cabe.

Campos de MarketContext relevantes: current_day_high_so_far,
current_day_low_so_far, previous_day_high, previous_day_low, initial_balance_high,
initial_balance_low.

Exemplos de reasons permitidas: breakout has follow-through; close accepted
beyond clear level.

## BREAKOUT_PULLBACK

Descricao: teste da regiao rompida depois de um breakout aceito.

Contexto necessario: rompimento previo valido em nivel claro.

Condicoes minimas: preco volta para testar a regiao, pullback nao anula o
rompimento e candle de sinal confirma retomada.

Candle de sinal aceitavel: rejeicao da regiao testada com fechamento a favor da
continuidade.

Invalidacao: pullback volta para dentro e nega o rompimento, sinal falha ou
contexto muda para range/chop.

Quando virar WAIT: teste ainda esta se formando ou localizacao perdeu vantagem.

Quando virar INVALID: rompimento original nao era valido ou a retomada nao
aparece.

Campos de MarketContext relevantes: session_behavior, previous_day_high,
previous_day_low, initial_balance_high, initial_balance_low, vwap.

Exemplos de reasons permitidas: breakout pullback holds above level; signal
candle confirms continuation.

## FAILED_BREAKOUT

Descricao: preco rompe nivel relevante, nao sustenta e fecha de volta para
dentro da faixa anterior.

Contexto necessario: range claro, extremo de sessao ou nivel previo relevante.

Condicoes minimas: rompimento visivel, falha de sustentacao, retorno para dentro
e candle de rejeicao aceitavel.

Candle de sinal aceitavel: candle mostra rejeicao do rompimento e fechamento de
volta para dentro.

Invalidacao: tendencia forte continua atraves do nivel ou falha nao e confirmada.

Quando virar WAIT: preco apenas tocou o nivel, candle ainda nao fechou ou a
tendencia contra o trade ainda e forte.

Quando virar INVALID: usado contra tendencia forte sem sinal claro ou baseado em
vocabulario fora da doutrina.

Campos de MarketContext relevantes: previous_day_high, previous_day_low,
current_day_high_so_far, current_day_low_so_far, range_position,
is_middle_of_range.

Exemplos de reasons permitidas: failed breakout returned inside range; rejection
at range extreme.

## REVERSAL_AFTER_CLIMAX

Descricao: reversao potencial apos movimento esticado com rejeicao em nivel ou
longe da VWAP.

Contexto necessario: movimento climatico, extensao relevante e localizacao clara.

Condicoes minimas: movimento esticado, distancia relevante da VWAP ou nivel,
candle de rejeicao e confirmacao conservadora.

Candle de sinal aceitavel: rejeicao visivel com fechamento contra o movimento
esticado.

Invalidacao: pressao da tendencia segue forte, nao ha confirmacao ou stop fica
grande demais.

Quando virar WAIT: extensao insuficiente, candle fraco ou confirmacao pendente.

Quando virar INVALID: tentativa de adivinhar topo/fundo sem contexto.

Campos de MarketContext relevantes: vwap, session_behavior, range_position,
previous_day_high, previous_day_low, current_day_high_so_far,
current_day_low_so_far.

Exemplos de reasons permitidas: climax rejection near level; reversal signal
needs confirmation.

## RANGE_EXTREME_SCALP

Descricao: scalp conservador somente em extremo de range claro.

Contexto necessario: trading range bem definido.

Condicoes minimas: operar apenas extremos, nunca no meio do range, alvo menor e
espaco suficiente.

Candle de sinal aceitavel: rejeicao do extremo com fechamento para dentro do
range.

Invalidacao: range estreito demais, chop excessivo, meio do range ou sem espaco
para alvo.

Quando virar WAIT: extremo nao esta claro, alvo e curto demais ou candle e fraco.

Quando virar INVALID: trade no meio do range ou range sem estrutura.

Campos de MarketContext relevantes: is_middle_of_range, range_position,
current_day_high_so_far, current_day_low_so_far, vwap.

Exemplos de reasons permitidas: range extreme rejection; middle of range avoided.

## NO_TRADE

Descricao: decisao para qualquer condicao que nao pertence ao playbook.

Contexto necessario: qualquer contexto sem setup permitido.

Condicoes minimas: clareza insuficiente, conflito de contexto, dado ruim ou setup
fora da doutrina.

Candle de sinal aceitavel: nenhum; NO_TRADE nao e entrada.

Invalidacao: nenhuma. Se um setup permitido aparecer, avaliar novamente.

Quando virar WAIT: sempre que a melhor decisao for aguardar.

Quando virar INVALID: quando a proposta de trade viola regra bloqueadora.

Campos de MarketContext relevantes: todos os campos que explicam por que nao ha
trade.

Exemplos de reasons permitidas: no allowed setup; context unclear; risk/reward
below minimum; WAIT.
