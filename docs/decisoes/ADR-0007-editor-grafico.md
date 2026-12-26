# ADR-0007 — Editor gráfico e de armaduras (núcleo 2D com aplicações e ferro inteligente)
Estado: Aprovado pelo Eng. Rodrigo em 12/11/2026 (01h00). As decisões de rumo (1 a 5 abaixo) foram respondidas por ele
às 00h30. | Gate: G03 (motor vetorial 2D, em parte) e G10A/G11 (editor de
armaduras). PLANEJAMENTO 11.5.

## Problema
O Eng. Rodrigo pediu (12/11/2026 00h04) um editor gráfico parecido com o editor de armaduras do TQS. Ele deve servir
para três coisas:

- editar os desenhos que o Estructo gera (detalhes de armadura de pilares, vigas, fundações e outros elementos);
- editar os detalhes típicos;
- reaproveitar o que a planta já tem (ferramentas de desenho, snaps, comandos, modos de seleção, medidas e modo de
  plotagem).

Pedidos que vieram depois, na mesma conversa:

- 00h17: o detalhamento que os apps da família geram (MuroCalc, FundaCalc, CalcPunc, VigaCalc com protensão e
  SapataCalc) é o estilo que o Estructo tem de entregar.
- 00h19: os ferros aparecem em 3D com geometria realista, com detecção de interferências e da necessidade de
  engarrafamento (pilares e vigas).
- 00h20: os textos de ferro usam a fonte Romans, como no TQS.

Hoje o núcleo de desenho (vista, snaps, seleção, comandos, anotações e plotagem) está dentro da planta de fôrmas, em
`estructo_ui/planta/vista.py`. Ele não tem documento próprio, nem objeto de ferro.

## Alternativas consideradas
1. **Editor único com aplicações (escolhida, decisão 1).** Um núcleo 2D comum e uma aplicação por tipo de documento:
   planta de fôrmas, detalhe típico, armadura de viga, armadura de pilar, armaduras de fundação e de muro, punção e
   prancha. Cada aplicação acrescenta os seus objetos e o seu grupo na ribbon. É o desenho do EAG do TQS: um
   executável só, com o menu escolhido pelo sistema e subsistema gravados no desenho
   ([Módulo TQSEAG](https://docs.tqs.com.br/Docs/PrintAllReport/1558845284?language=pt-BR)).
2. **Programa separado para armaduras.** Duplicaria snaps, seleção, comandos, estilos e desfazer, e os atalhos
   ficariam diferentes entre a planta e o editor.
3. **Editar o DWG/DXF como fonte (o desenho é o dado).** É o modelo do editor do MuroCalc e do VigaCalc (a cena é o
   próprio DXF decomposto). Perde a ligação entre a barra, a tabela, o resumo e o 3D, e cai no problema que o TQS
   documenta: o Editor Rápido regenera o DWG e as edições gráficas feitas antes se perdem
   ([Editor Rápido de vigas](https://docs.tqs.com.br/Docs/Details?id=3763&language=pt-BR)).

## Evidências
- **TQS.** O AGC estende o EAG com ferros como entidades com atributos e grips
  ([Editor de Armaduras](https://docs.tqs.com.br/Docs/Details?id=3748&language=pt-BR)). Os tipos são reto, genérico,
  estribo retangular, estribo genérico e grampo, mais corrido e variável
  ([Tipos de ferros](https://docs.tqs.com.br/Docs/Details?id=3749&language=pt-BR)). A faixa de distribuição associada
  recalcula a quantidade ([Faixas](https://docs.tqs.com.br/Docs/Details?id=1028210947&language=pt-BR)). A tabela de
  ferros inserida não se atualiza sozinha
  ([Comandos Globais](https://docs.tqs.com.br/Docs/Details?id=3752&language=pt-BR)).
- **Telas do TQS V22 enviadas pelo Eng. Rodrigo.** Ficam fora do repositório, em `REF-TQS\EAG E FERRO INTELIGENTE`:
  - Armação de vigas: a aba Ferros tem os grupos Comuns, Retos, Estribos, Grampos, Estribos genéricos, Linhas,
    Corte e Faixas. Os campos comuns são posição, NF, multiplicador, bitola, espaçamento e cobrimento; os comandos
    de linha são converter, duplicar, associar, juntar, cortar e cotar.
  - Edição rápida de pilares: tem as abas Geral (pilar, lance, seção), Armaduras (longitudinal e transversal) e
    Cálculo (verificar seção, efeitos locais, curvas de interação).
- **Estructo.** A planta já reúne:
  - snaps configuráveis (J.19), seleção e arrasto;
  - comandos de domínio com desfazer e nomes estáveis (H.1 a H.4);
  - anotações, cotas, hachuras e estilos (J.11 a J.17), fontes (J.18d) e medir (J.21);
  - modo de plotagem, detalhes típicos (J.20, J.20d) e a vista 3D VTK (G02).

  O formatador de chamada, tabela de ferros e resumo de aço existe sem desenho (F.3).
- **Família.** `montagem3d.py` do VigaCalc já faz barras 3D no eixo, engarrafamento nas emendas e colisão (D48 do
  VigaCalc). O MuroCalc, o FundaCalc, o SapataCalc, o CalcPunc e o VigaCalc geram DXF de armação no padrão do
  escritório (inventário E.1).

## Restrições
- Licença proprietária de uso comercial (07/11/2026): ezdxf (MIT) serve; LibreDWG (GPL) não.
- `estructo/` sem Qt: documento de desenho, ferro, faixas, tabela, regras de detalhamento e colisão ficam em
  `estructo/`. Vista, ferramentas e janelas ficam em `estructo_ui/`.
- Toda alteração passa por comando de domínio com desfazer e parâmetros serializáveis (PLANEJAMENTO 10.1, MCP).
- Ativos do escritório usados pelos apps (carimbos, drenagem, prancha A1, blocos de ancoragem) e as telas do TQS não
  entram no repositório sem liberação.

## Escolha proposta
1. **Editor único com aplicações** (decisão 1: "único").
   - O núcleo 2D sai de `vista.py` para um pacote próprio, com: documento de desenho (tipo, escala, níveis,
     objetos), vista (zoom, pan, grade), snaps, seleção, comandos genéricos, grips, desfazer, estilos e modo de
     plotagem.
   - A planta de fôrmas passa a ser a primeira aplicação, sem mudar o comportamento.
2. **Os dados do Estructo são a fonte; DWG e DXF são saída** (decisão 2: "ok").
   - O desenho de armação é a representação dos ferros e se reconstrói sempre igual a partir deles.
   - Toda edição, pelo formulário ou pelo desenho, vira comando sobre os dados, e a reconciliação B/U/N (11.3)
     preserva o que o usuário mudou.
   - DWG ou DXF de fora abre como desenho simples, e o comando "Transformar em ferro" reconhece as barras, como no
     TQS.
3. **Só DXF por enquanto** (decisão 3).
   - O DXF exportado leva os níveis convertidos pelo arquivo único do F.5 e, em cada entidade de ferro, a identidade
     do ferro em XDATA. Assim o Estructo reabre o arquivo e reconstrói os ferros.
   - DWG direto fica para o ADR da biblioteca DWG do G03.
4. **Ferro inteligente.** Cada posição (N1, N2...) tem três partes:
   - barra: aço, bitola, forma em trechos e arcos, raio de dobra pela NBR 6118, cobrimento e convenção de cota;
   - distribuição: quantidade ou faixa com espaçamento, multiplicador e variações;
   - representação: linhas nas vistas, forma rebatida, chamada, faixa e cota.

   Só a barra muda o comprimento e a massa. A tabela de ferros e o resumo de aço são objetos ligados aos ferros e
   estão sempre atualizados. A conferência de posição repetida, faixa sem ferro e raio mínimo é contínua. Editar não
   é verificar resistência: o ferro editado fica "necessita verificação" (11.2, 11.3).
5. **Textos de ferro em Romans**, como no TQS: chamada da barra, cotas do ferro, tabela de ferros e resumo de aço. Os
   demais textos seguem o J.18d.
6. **Estilo da família como referência de aceite** (pedido de 00h17).
   - Cada app vira uma aplicação. As regras de armação dele passam a gerar ferros inteligentes.
   - Para casos de teste com dados sintéticos, o DXF que o app gera hoje é a referência. Camadas, textos, cotas,
     posições e tabela têm de ser reproduzidos, com tolerância aprovada antes, como nos casos do TQS.
   - Ordem (decisão 5): sapata e estaca, depois muro e punção, por último viga com protensão. Pilar segue a
     referência Eberick (decisão de 05/11/2026; substituída em 12/11/2026 pelas pranchas de pilares do escritório, D-231).
7. **Ferros em 3D e interferências** (pedido de 00h19).
   - O mesmo ferro gera a barra 3D na vista VTK, com o diâmetro envolvente e o raio de dobra. A seleção fica ligada
     entre o 2D e o 3D.
   - A colisão segue o PLANEJAMENTO 12: classes C1 a C5, nó viga–pilar com prioridade de camadas e resolução
     assistida.
   - O engarrafamento é proposto na emenda e na mudança de seção dos pilares e nas emendas e nós das vigas. O
     desvio segue a NBR 6118 (item a conferir na edição vigente).
8. **Ordem das fases** (decisão 4: "como você achar melhor"), na Fase P do ROADMAP: P.0 este ADR, P.1 núcleo,
   P.2 editor de detalhes típicos, P.3 ferro inteligente, P.4 3D e interferências, P.5 DXF, P.6 aplicações da
   família e por elemento, P.7 pranchas (G11A).

## Consequências
- O motor vetorial 2D do G03 fica decidido para a tela: `QGraphicsView`, como no ADR-0006, agora como núcleo comum.
  A saída de prancha em PDF e DXF continua no G03, sobre o mesmo documento de desenho.
- O inventário E.1 muda: os desenhos dos apps deixam de ser só "referência" e passam a ser o padrão de saída, com
  teste.
- A Fase F (padrão de desenho) e o F.5 (níveis → camadas) passam a ser dependências diretas da P.5.
- Risco: a extração do núcleo mexe em `vista.py`, com 5,3 mil linhas e a maior parte dos testes de interface. Por
  isso a P.1 não muda comportamento, e a suíte da Fase J tem de ficar verde.

## Condição de revisão
Revisar se a extração do núcleo (P.1) não couber sem regressão. Revisar também se o desempenho do `QGraphicsView`
com um detalhe grande passar de 100 ms por edição: referência são os 16 mil traços de uma folha de muro da
biblioteca do escritório. Por fim, revisar quando o ADR da biblioteca DWG (G03) for decidido.
