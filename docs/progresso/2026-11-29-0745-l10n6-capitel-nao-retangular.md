## 29/11/2026 — L.10n6 Capitel não retangular na laje nervurada

### O que mudou

- `lajes/nervurada`: `retangulos_do_capitel` corta o capitel de lados paralelos aos eixos (L, T, U, cruz) em faixas
  ao longo de cada direção das barras; `dimensionar_regioes` cria uma região por faixa e direção (`RegiaoMacica.faixa`,
  «x2»), com a D-502 em cada uma e, havendo pilar sem viga no capitel, o negativo da D-503 em toda faixa com m−
  (`_direcao_da_regiao`, `caixa_macica_da_faixa`). As nervuras tiram o cortante dentro das faixas da direção delas.
  `esforcos_na_regiao` aceita `fora_v` (cortante da punção em volta do pilar). Hipóteses na D-505.
- `puncao/do_modelo`: capitel como polígono; `alcance_no_poligono` mede a folga do C″ de cada face até a borda real.
- `modelo/comandos_modelador.inserir_capitel_poligonal` e o botão «Capitel poligonal» (Lajes › Capitéis e nervuras):
  vértices e Enter, recusa lado inclinado; ícone `capitel_poligonal.svg`.
- `planta.capiteis_do_pavimento`: rótulo do capitel não retangular no meio da maior faixa.
- `aplicacoes/laje_desenho`: a barra da região maciça sobre texto fixo (nome do pilar) pesa 20; sobre a chamada de
  outro ferro, 1 (ela ainda anda na 2ª passada).
- `lajes/memoria`: título com a faixa e a linha do capitel não retangular.
- Testes: `tests/test_capitel_nao_retangular.py` (faixas do L, cruz e U à mão; folga do C″ à mão; laje lisa com
  capitel em cruz; L sem pilar na nervurada com vigas; comando; desenho sem barra sobre o nome do pilar) e
  `test_capitel_poligonal_em_l` na interface (vazios que saem contados à mão).

### Pendências

- L.10n7: ρ da punção pelas barras do capitel; borda livre da maciça (L.7c).
- `test_varredura_comandos` já falha na main (prefixo «piscinas» fora dos grupos), não é desta entrega.
