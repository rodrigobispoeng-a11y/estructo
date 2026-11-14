# Referência dos memoriais da família (P.9a)

Inventário de 14/11/2026, feito para o memorial único do edifício (P.9). Os repositórios da família foram só lidos;
nenhum código foi copiado. Fontes, todas somente leitura:

| App | Arquivo do memorial |
|---|---|
| SapataCalc | `sapcalc/memorial.py`, `sapcalc/memorial_alavanca.py` |
| FundaCalc | `memorial.py` (estacas), `blocos/memorial.py` (blocos por Nokkentved) |
| CalcPunc | `memorial.py`, `relatorio_texto.py` |
| MuroCalc | `murocalc/memoria.py`, `murocalc/memoria_cortina.py`, `murocalc/pdf_memoria.py` |
| FNSvigas (VigaCalc) | `memorial.py` |
| Nokkentved | `memorial.py` (versão antiga; a atual está no FundaCalc, `blocos/memorial.py`) |

O padrão editorial comum está no FundaCalc, em `docs/PADRAO-MEMORIAL-PDF.md`:
- A4 retrato, monocromático, Arial 12/16 pt justificado, tabelas em 10 pt só com fios horizontais;
- cabeçalho e rodapé em todas as folhas, «Código · Rev. NN · data» e «X / Y»;
- situação escrita por extenso: ATENDE, NÃO ATENDE, PENDENTE, RESSALVA ou NÃO VERIFICADO;
- dado ausente escrito como «Não informado», nunca zero;
- ordem das seções: objeto, síntese com conclusão condicionada, dados e premissas, métodos, desenvolvimento,
  capacidade e serviço, armadura e detalhamento, pendências, referências, anexo de fundamentação.

## 1. Cada memorial

| App | Estrutura (seções) | Grau de detalhe | Unidades | Segue o padrão? | O que falta |
|---|---|---|---|---|---|
| SapataCalc, sapatas | Capa; sumário; 1 Resumo (verificações por combinação); 2 Normas, premissas e materiais; 3 Geometria e ações; 4 Solo; 5 Verificações geotécnicas; 6 Dimensionamento; detalhamento e quantitativo; pendências e referências | Cada verificação tem um quadro de equações com o item da norma e uma tabela de resultados | kN, kN·m, kPa, MPa, cm² | Sim: monocromático, cita o padrão | Não tem a seção «Objeto e escopo» nem a «Conclusão condicionada» do padrão. Usa kN, e o Estructo mostra tf na tela |
| SapataCalc, alavanca | Capa; sumário; resumo com o estado geral; fundamentação; dados; reações por combinação; viga alavanca (diagramas V e M, dimensionamento); sapata de divisa e sapata do P2 por combinação; detalhamento; observações | Passo a passo da viga e das duas sapatas | kN | Parcial: usa os estilos do memorial das sapatas, mas tem duas cores fora da paleta (#eef3fb e #b9b8b2) e «Atende» em caixa baixa | Sair da paleta azul; situação em maiúsculas; conclusão condicionada |
| FundaCalc, estacas | É a referência do padrão: objeto; síntese; dados; métodos; desenvolvimento por método com a rastreabilidade das parcelas; tração e grupo; capacidade estrutural; armadura em blocos curtos; pendências; anexo de fundamentação | Detalhado: cada método com quadro comparativo e gráficos do diagrama e da curva | tf, tf·m, m | Sim (é a referência) | Nada para o P.9; só a capacidade geotécnica entra no Estructo depois |
| FundaCalc, blocos (Nokkentved) | Capa; sumário; objeto; síntese e condições de uso; dados; resumo por bloco; travamentos; memória de cada bloco com a planta; conclusão condicionada e pendências; referências; anexo de fundamentação | Por bloco, com as reações em cada estaca | tf, tf·m | Sim | O dimensionamento do bloco (bielas, tirantes) não está nele: fica com a frente de blocos (Q.10) |
| CalcPunc | Capa; sumário; 1 Resumo; 2 Fundamentação teórica; 3 Critérios adotados; um capítulo por pilar; quantitativo geral (com mais de um pilar); observações e referências | Por pilar, com o desenho do detalhamento igual ao da tela e do DXF | tf, tf·m, MPa, cm | Sim | A ordem não é a do padrão (critérios depois da fundamentação; falta a síntese com a conclusão condicionada) |
| MuroCalc | Por trecho: 1 dados; 2 empuxo; 3 forças e momentos; 4 estabilidade (a global fica à parte); 5 esforços ELU/ELS; 6 dimensionamento NBR 6118; 7 armaduras e quantitativo; 8 hipóteses e pendências. Resumo do projeto com o quadro dos trechos (pior estado), o quantitativo consolidado e as hipóteses conservadoras. A cortina tem memória própria | Rastreável por trecho: cada número sai das linhas `memoria`, `hipoteses`, `avisos` e `pendencias` do motor, sem recalcular | kN, kN·m | Sim: o PDF cita o padrão | Usa kN. As referências internas (dúvidas, caminhos) são limpas do texto, e o Estructo deve fazer o mesmo |
| FNSvigas (VigaCalc) | Capa; sumário; 1 Objeto e escopo; 2 Síntese e ressalvas; 3 Entradas, critérios e materiais; 4 Flexão; 5 Cortante e torção; 6 ELS; 7 Conclusão e pendências; 8 Detalhamento; 9 Referências; Anexo A | Passo a passo: cada expressão escrita, com os valores substituídos e o item da NBR 6118:2026 («roteiro de estudo») | tf, tf·m, MPa | Sim: é a versão mais recente do padrão | Nada; é o modelo do detalhado |
| Nokkentved (repositório próprio) | Capa; sumário; resumo; fundamentação; dados; memória por bloco; travamentos; resultado; referências | Por bloco | tf | Não: colorido (verde, azul, vermelho, laranja), com «OK» | Substituído pelo FundaCalc, `blocos/memorial.py`. Não usar como referência |

## 2. O que é comum, o que é resumo e o que é passo a passo

- **Comum a todos:** capa com identificação e quadro de revisões; sumário; resumo ou síntese com a situação de cada
  verificação; dados e critérios; desenvolvimento; detalhamento com tabela de aço; pendências e referências.
- **Resumo (o padrão do memorial do edifício):** a síntese de cada app, isto é, o quadro «Verificação | Resultado
  (solicitante / resistente) | Situação» por elemento e combinação. No SapataCalc, CalcPunc e MuroCalc ela já é uma
  tabela separada, fácil de juntar.
- **Passo a passo (o detalhado):** as seções de desenvolvimento, com quadro de equações (expressão com números e item
  da norma). FNSvigas e MuroCalc dão o grau mais fino; SapataCalc e CalcPunc dão uma tabela por verificação.
- **Melhor estrutura de dados:** a do MuroCalc. A memória é uma lista de seções com blocos tipados (`paragrafo`,
  `aviso`, `chave_valor`, `formulas`, `tabela`, `verificacao`), montada no domínio sem interface. A tela e o PDF só
  desenham. Os outros apps montam o PDF direto do resultado, sem essa camada intermediária.

## 3. Diferenças a resolver no P.9b e no P.9c

1. **Unidades.** SapataCalc e MuroCalc usam kN; FundaCalc, CalcPunc e FNSvigas usam tf. O Estructo decidiu tf na tela
   e kN interno (decisões do Eng. Rodrigo). Proposta: o memorial do edifício segue a tela (tf, tf·m), com a conversão
   na borda, como na tela.
2. **Situação.** Padronizar ATENDE, NÃO ATENDE, PENDENTE, RESSALVA e NÃO VERIFICADO em maiúsculas. Na Central de
   avisos, o NÃO ATENDE vem dos avisos de cada frente.
3. **Ordem das seções.** Seguir o `PADRAO-MEMORIAL-PDF`, que o FNSvigas e o FundaCalc já seguem: a síntese com
   conclusão condicionada antes dos dados.
4. **Hipóteses conservadoras.** O MuroCalc transforma as dúvidas citadas pelo motor em frases de obra. No Estructo,
   cada `docs/duvidas/D-<n>.md` marcado como hipótese conservadora vira uma frase do memorial, sem o número interno.
5. **Revisão.** No Estructo, a revisão do memorial vai seguir a lista de emissão (P.9f), e não a data do cálculo.

## 4. O que os motores do Estructo já entregam (para o P.9b)

- Sapata (`estructo/aplicacoes/sapata.py`), alavanca (`alavanca.py`) e muro (`muro.py`) hoje entregam o
  **detalhamento** (posições, avisos; o muro também pendências), e não as verificações. O dimensionamento entra com
  os esforços (G04T/G10A) e, no muro, com o P.6c8.
- Os avisos de cada frente já chegam à Central de avisos (P.13) por contrato próprio. A estrutura comum do P.9b deve
  usar o mesmo identificador de elemento, para o memorial e a Central apontarem o mesmo item.
- Proposta para o P.9b: um tipo `Memoria` no domínio (sem Qt), com seções e blocos como no MuroCalc mais o bloco
  `verificacao` (nome, solicitante, resistente, razão, item da norma, situação). Cada motor devolve a sua `Memoria`.
  O memorial resumido junta só os blocos `verificacao`; o detalhado junta tudo.
