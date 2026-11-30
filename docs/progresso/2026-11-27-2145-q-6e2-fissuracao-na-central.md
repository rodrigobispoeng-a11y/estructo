## 27/11/2026 — Q.6e2: abertura de fissuras dos tirantes na Central, com a armação adotada (21h45)

**Item:** pendência do Q.6e (ligar à Central e à armação adotada), fila do HANDOFF item 2.

**O que mudou:**
- `processamento.processar`: as combinações frequentes da análise chegam ao bloco em `BlocoProcessado.frequentes`
  (fora da envoltória das reações, que continua com ELU e característica);
- `fissuracao.verificar_armacao(bloco, armacao, frequentes, criterios, wk_lim)`: a maior tração de serviço de cada
  linha de tirantes (treliça da frequente) nas barras adotadas da faixa sobre as estacas (uma ou duas camadas), com o
  espaçamento = 1,2·D/(n − 1) da camada de baixo (largura da faixa da 22.7.4.1.1; hipótese conservadora: a largura
  do desenho, 0,8·D da D-480, daria Acri menor e wk1 menor) e a altura da barra = max(cobrimento, embutimento)
  (D-202). Malha uniforme (D-437): a soma das trações da direção na malha inteira. Linha sem barras próprias
  (diagonal) e treliça de serviço sem solução: não verificada, com aviso;
- `fissuracao.wk_limite(caa)`: Tabela 13.4 pela CAA do edifício (I 0,4; II e III 0,3; IV 0,2; desconhecida 0,2,
  conservadora), a mesma das vigas;
- Central: BLO-21 (erro, como o VIG-07 das vigas) na pior linha acima do limite; a verificação que não rodou vai ao
  BLO-14.

**Oráculos:** `test_armacao_adotada_a_mao` (4 estacas, 5 ø16 com T = 243,75 kN de Blévot, C25: wk1 = 0,3087 e
wk2 = 0,1863 mm à mão); `test_armacao_adotada_reprova_e_vai_a_central` (3 ø16: wk2 = 0,517 mm, BLO-21);
`test_fissuracao_com_a_armacao_adotada` (fatia de 2 estacas, σs = T/(4·0,785) e wk2 à mão com C30).

**Sem mudança de desenho.**

**Pendências:** estribos horizontais do BLO-20 no detalhe; fissuração do bloco flexível pelas tensões do sólido (hoje
pela treliça de serviço, que pode não fechar).
