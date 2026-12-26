## 05/12/2026 — L.7c4: furo na laje maciça (13.2.5.2, 20.2)

O que mudou:
- `lajes/painel.py`: a maciça aceita furo retangular alinhado aos eixos (`Painel.furos`), o da laje e a abertura do
  pavimento nela; outro formato ou encostado na viga continua erro.
- `lajes/furos.py` (novo): barras que atravessam o furo cortadas (as inteiras em duas faixas, as cortadas em dois tocos
  até a face menos c), reforço equivalente dos dois lados (metade de cada lado, no mínimo 2, a cada 5 cm), ancorado
  máx(ℓb; critério) além da face; dispensa da 13.2.5.2 conferida, com aviso fora dela.
- Critério novo `lajes_furo_reforco_alem_da_face` (padrão 50 cm, o do escritório para a treliçada).
- `lajes/processamento.py`: furos depois das faixas e antes do colapso; o negativo de continuidade da vizinha que passa
  pelo furo também é cortado.
- Desenho: reforço sem faixa e sem espaçamento, chamada em duas linhas fora do furo, em cata-vento; tocos com a barra
  representativa, a linha da faixa e a chamada escolhidas pelo menor número de cruzamentos
  (`_posicionar_faixas_dos_tocos`); `ferro_desenho`: chamada de lado imposto em duas linhas e fração ao longo da barra
  (opcionais; o resto fica igual).
- Hipóteses na D-508.

Testes: `tests/test_laje_macica_furo.py` (oráculo à mão: barras cortadas, tocos, As,int, n, ℓb, comprimento, posições,
dispensa; CT-25d pela grelha: nenhuma barra no furo, reforço, planta).

Pendências: ok visual do Eng. Rodrigo (capturas em fatia-laje/macica-furo/); L.7c4b (U nas faces do furo grande e
diagonais nos cantos); L.7c5 armadura de canto. Na positiva do CT-25d a chamada do N1 da esquerda ainda encosta na do
N4 de baixo (arranjo das faixas, como no achado da L.10n7b).
