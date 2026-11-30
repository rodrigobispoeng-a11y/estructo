## 27/11/2026 — Q.7a: bloco flexível no processamento global

Fatia 1 do bloco flexível (pedido do Eng. Rodrigo de 22/11/2026, retomado em 27/11). O motor sólido, o
dimensionamento e o visualizador de tensões já estavam na main (#556); aqui eles entram no fluxo do edifício.

O que mudou:
- `solido`: `preparar` (montagem e redução uma vez), `forcas_reduzidas`, `resultado`; `resolver_varios` (gradientes
  conjugados com Jacobi em várias colunas de uma vez), `unitarios`/`coeficientes` (superposição) e resultantes de
  seção em várias colunas (`_forcas_na_linha` vetorizada). `calcular` continua com o mesmo resultado.
- `flexivel`: `calcular` dividido em `_geometria` + `_dimensionar`; `calcular_varios` e `Envoltoria` (maior As
  inferior e superior por direção, falhas, combinação crítica, sólido de uma combinação para a tela, `compactar`);
  `ResultadoFlexivel.reacoes`.
- Critério `blocos_flexivel` (automático pela D-211, só bielas e tirantes, sempre pelo sólido).
- `blocos.processamento`: bloco flexível vai ao sólido em todas as combinações ELU; estaca sem rigidez com E·A/L
  (D-650 item 3); `necessidades_flexivel` (malha uniforme com a maior entre sólido, treliça e distribuição; superior pelo
  momento negativo); coluna «Método» e malha nas colunas «Inferior x/y» dos Resultados.
- `armacao`: `Necessidades.as_superior_x/y` e `flexivel`; o ∩ de cima da gaiola leva a armadura superior; o bloco
  flexível retangular usa o arranjo de malha uniforme (D-437) mesmo em grade.
- Central: BLO-16 (verificação do flexível não atende), BLO-17 (método e armadura superior), BLO-18 (sólido pedido
  e não rodou); com o sólido, BLO-04/05/08/10 da treliça descem a aviso.
- Resultados dos blocos: botão «Sólido 3D e tensões…» abre o visualizador na combinação crítica, com seletor das
  combinações ELU.
- Dúvida D-650 (hipóteses 1 a 7, perguntas a e b).
- Testes: `tests/test_blocos_flexivel_processamento.py` (superposição igual ao cálculo um a um, equilíbrio à mão,
  classificação D-211 à mão, processamento, rígido fica na treliça, critério).
- Capturas: `docs/capturas/q7a-flexivel-*.png`.

Pendências: D-650 a e b; D-438 e D-439 seguem abertas. Tempo do sólido: cerca de 40 s num bloco de 6 estacas com 4
combinações; o bloco de 9 estacas do VF-07 ainda leva minutos por unitário (pré-condicionador melhor fica para a
fatia 2). Próximas fatias: bloco de vários pilares do pórtico à emissão; placa/grelha × sólido e casos novos.
