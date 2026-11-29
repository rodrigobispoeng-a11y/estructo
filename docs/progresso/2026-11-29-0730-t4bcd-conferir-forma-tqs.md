## 29/11/2026 — T.4b, T.4c, T.4d Conferência da fôrma importada do TQS (lajes, sapatas, eixos, cotas e relatório)

Pedido (coordenador, 29/11/2026, depois do #777): o resto da conferência da fôrma (lajes, cotas e o relatório na
tela).

O que mudou:
- `tqs/formas_dxf.py`: lê também NOMELAJE, DIMLAJE, SAPATAS, o título da sapata (camada «73»), EIXOS, TITEIXOS,
  INSPIL e as COTAS (valor + os dois pontos medidos, LINE de comprimento zero; a cota só entra se o valor for a medida).
  `conferir` devolve `ConferenciaForma` (diferenças, contagem por tipo, notas); `comparar` continua devolvendo a lista.
  Lajes: nome (pelo título do LDF), espessura e nome dentro da laje certa. Sapatas: arestas da base, do colar e das
  quinas. Cotas: os dois pontos caem numa face, centro de pilar ou sapata ou eixo do Estructo (1 mm, D-798); sem eixos
  no Estructo valem os da fôrma do TQS; cota de ponto sem nada na própria fôrma do TQS vai para as notas (D-799).
  Títulos do LDF agora valem também para pilares e lajes (`P901 'PB1'`, `L8001 'E1'`). `conferir_edificio` faz o
  edifício inteiro pela pasta do TQS (uma `FOR<nnnn>.DXF` por planta).
- `tqs/importar_ldf.py`: folga do colar das sapatas pela seção real do pilar que nasce nelas (D-799). Achado pela
  conferência: S7, S14 e SB3 do edifício de conferência tinham o topo 36 × 47 ou do tamanho do pilar, e o TQS desenha
  29 × 40.
- Tela: «TQS › Conferir a fôrma» (`estructo_ui/janelas/conferir_forma_tqs.py`, ícone novo): pasta, uma linha por planta,
  diferenças e notas, dois cliques levam ao elemento ou apontam o ponto da cota, «Copiar relatório». Captura sintética
  em `docs/capturas/T.4d.png`.
- Edifício de conferência (cópia de trabalho da nuvem, fora do repositório): 00-TOPO-FUN × FOR0002 confere (18 pilares,
  18 sapatas, 28 cotas; 8 só entre eixos do TQS e 3 não conferíveis, nas notas). As outras plantas não têm FOR*.DXF na
  cópia.
- Testes: `tests/test_tqs_formas_dxf_t4b.py` (oráculos à mão: face a face 380 → 383 com o P2 3 cm à direita, eixos 250
  → 252, base 5 cm mais larga tira 5 das 12 arestas, folga (29 − 19)/2 = 5 e não (29 − 12)/2 = 8,5; janela e comando).

Revisor: reprovado na 1ª rodada (cota até face de viga deslocada caía nas notas: a camada VIGAS, as bordas 237 e o
BURACO não eram lidos como referência do TQS; cotas só entre eixos do TQS contavam como conferidas). Corrigido, com
teste. Lista (não bloqueia): exigir o mesmo tipo de referência dos dois lados; «h=..» procurado só abaixo do nome (laje
com nome girado); sem teste de sapata associada nem de pilar circular em sapata girada fora de múltiplo de 11,25°.

Pendências: T.4e (contorno das lajes, faces das vigas, lajes numa fôrma real de pavimento: falta a FOR0004 do 02-TERREO
na cópia da nuvem); D-799 e D-798 no aceite do G11T.
