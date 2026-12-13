## 13/12/2026 — IU.F77 (M1c): placa pronta para ligar por padrão (tracejado, tela branca, Intel)

**O que mudou**

- `placa.py` / `placa_tracos.py`: a caneta fina (cosmética até 1 px, ou de largura na tela até 1 px) tem o tracejado
  do `QCosmeticStroker` do Qt 6 (qcosmeticstroker.cpp): padrão em 1/64 de pixel (`int(v * 64)`, mínimo 1), contado
  pixel a pixel no eixo maior do segmento, a partir do segmento recortado pelos limites da imagem da janela
  (`clipLine`, −1 .. largura + 1), com as pontas quadradas de meio pixel só no começo e no fim de subcaminho aberto
  (`capAdjust`) e o resto do padrão passando ao segmento seguinte do subcaminho. Com o padrão inteiro menor que 1 px,
  o `Dasher::adjust` do Qt avança um elemento por pixel: pontilhado de 2 px (as cubetas fora de escala). Registro
  novo `qm` por traço (eixo maior acumulado e sinais das pontas); uniforme `u_janela` (vista na janela).
- A vista da placa ficava BRANCA enquanto a placa montava a cena (troca de pavimento, mudança grande): o QPainter
  da camada, depois do `paintEvent` do Qt, preenchia a vista com a cor da paleta (`autoFillBackground`, ligado pelo
  `QGraphicsView`). Desligado na vista da placa.
- Depois do desenho, o divisor das instâncias volta a 0 nos atributos do VAO 0 (onde o QPainter desenha): suspeita
  do fundo, da grade e dos «!» sumidos na Intel UHD.
- Medidor: espera a placa montar antes do quadro inteiro e das capturas; com a placa, guarda a memória dela depois do
  fundo, depois da placa e no fim do quadro (`ESTRUCTO_PLACA_DIAG`, `PintorPlaca.diag`).

- Contexto da placa no perfil NÚCLEO (`ESTRUCTO_PLACA_PERFIL=compat` volta ao antigo). Na Intel UHD (driver
  30.0.101.1273) o perfil de compatibilidade 3.3 dava GL_INVALID_OPERATION já ao começar e a cada quadro: tudo o que o
  QPainter pinta na vista da placa sumia (fundo preto ou o quadro anterior por baixo, sem grade, sem «!»). Desligar
  as outras correções uma a uma não mudou nada; no núcleo o QPainter do Qt usa o VAO dele e o erro some.
- Correções desligáveis para diagnóstico: `ESTRUCTO_PLACA_SEM=tracejado,divisor,fundo`.

**Notebook (OBRA-7, P50):** RTX quadro depois do comando 120–160 → 8–9 ms, zoom 64–77 → 3–6 ms, pixels > 48 1,0–2,1 %
(fundo, grade e «!» iguais ao Qt, compatibilidade e núcleo); Intel (núcleo) quadro 93–128 → 18–25 ms, zoom
14–28 ms, mover pilar GARAGEM 375 → 275 ms, LAZER 583 → 373; capturas iguais às da RTX. Uma queda no driver da Intel
(igxelpicd64.dll) numa rodada não se repetiu em 3 rodadas seguidas.

**Teste:** `test_caneta_fina_leva_o_eixo_maior_e_as_pontas_como_o_qt` (oráculo à mão do eixo maior, das pontas e do
padrão em 1/64).

**Medidas (nuvem, xvfb + llvmpipe, OBRA-7, pixels diferentes > 48):** GARAGEM 2,5 → 1,1 %, GARAGEM de perto 0,8 %,
LAZER 3,2 → 1,8 %, LAZER de perto 1,0 %.

**Pendências:** cartão ao Eng. Rodrigo com capturas para ligar por padrão.
