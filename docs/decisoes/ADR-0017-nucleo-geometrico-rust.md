# ADR-0017 — Núcleo geométrico compilado em Rust (piloto PG.R1)

Estado: Aprovado pelo Eng. Rodrigo em 11/12/2026 14h04 Cuiabá (cartão: «Aceitar o ADR-0017») | Data: 11/12/2026

## Contexto

O ranking de desempenho de 11/12/2026 (3ª rodada) mostrou laços curtos sobre números que o Python faz devagar:

- `recorte_malha._fora` (recorte 3D dos sólidos, ao abrir obras grandes);
- `poligonos.ponto_no_poligono` chamado por `encontros._dentro` (4,9 milhões de vezes por comando em `marcar_emendas`);
- `sapatacalc.geometry.clip_positive` + `design._clip_convex` + `moments`, chamados pela busca do contorno crítico da
  punção nas sapatas (`puncao_busca`, 80 contornos por tentativa): 25 % de tempo próprio do global da OBRA-3 sem os
  pilares.

Ordem do Eng. Rodrigo (11/12/2026 17h06 UTC): primeiro cortar as contas repetidas e só depois portar para uma
linguagem compilada. Ele autorizou o piloto com estas três primitivas puras («pode prosseguir», 17h09 UTC); as rotinas
que as chamam (marcar emendas, recortar encontros, a malha) ficam em Python e continuam com as frentes de desempenho.

## Decisão

1. Pacote `nucleo/` em Rust, compilado com PyO3 0.30 e maturin 1.16 (ambos MIT OR Apache-2.0; nenhuma dependência
   GPL/AGPL, lista em `docs/inventario/LICENCAS.md`). Gera o módulo `estructo_nucleo`.
2. Cada função repete a referência em Python operação por operação, na mesma ordem, sem contração em FMA nem
   fast-math; onde o Python chama `math.hypot`, o Rust usa o algoritmo do CPython 3.13 portado. Resultado igual
   bit a bit, inclusive o tipo (`float` × `numpy.float64`), que entra no `repr` e na impressão digital.
3. A versão em Python continua no lugar e é a referência oficial. `estructo/geometria/nucleo.py` escolhe: com o
   módulo compilado, ele; sem ele (ou com `ESTRUCTO_NUCLEO=python`), o Python. O programa funciona igual nos dois.
4. Compila-se o laço inteiro, não só a conta de dentro (a passagem de argumentos custa mais que a conta):
   `Regiao(contorno, furos).dentro(x, y)` lê o prisma uma vez; `momentos_recorte_convexo` faz o recorte por todos os
   lados e os momentos numa chamada; `fora(a, b, pecas)` faz o laço das peças e dos planos.
5. Única mudança na referência: em `_fora`, o `a @ n + d` do numpy virou `fma(a2, z, fma(a1, y, a0·x)) + d`, que é
   exatamente o que o OpenBLAS fazia (200 mil casos, nenhuma diferença; a impressão digital da OBRA-7 é a mesma da
   main). Antes o resultado dependia da biblioteca BLAS e do processador; agora não.
6. CI: o job «núcleo Rust» (`.github/workflows/nucleo-rust.yml`) compila no Linux e no Windows hospedados e roda o
   teste de igualdade (`tests/test_nucleo_rust.py`) exigindo o núcleo. A suíte normal no Predator segue sem o
   núcleo, isto é, testa a reserva em Python.
7. Instalador: `instalador/construir.ps1` compila o núcleo quando o Rust (rustup) está instalado no Predator e o
   PyInstaller o leva junto; sem o Rust, avisa e o instalador sai com a reserva em Python.
8. Pronto para o Python sem GIL: o módulo não declara `gil_used`, a classe `Regiao` é imutável e as funções recebem
   e devolvem dados; a roda é por versão do Python (sem abi3), então o 3.14t ganha a sua quando chegar.

## Medidas (nuvem, 1 processo, mesma máquina, saída idêntica nos dois modos)

| Obra | Trecho | Python | Núcleo | Impressão digital |
|---|---|---|---|---|
| OBRA-7 | `marcar_emendas` (abrir o projeto) | 4,6 s | 1,8 s | igual (e igual à main) |
| OBRA-7 | `marcar_emendas` em matriz da main (fluidez, 11/12 20h UTC), com a `Regiao` em `_dentro_varios` | 1,4 s | 1,25 s | igual |
| OBRA-7 | recorte dos encontros inteiro | 15,6 s | 12,7 s | igual |
| OBRA-3 | Dimensionar sapatas (`sapatas.processamento.processar`) | 140–168 s | 66 s | igual |
| OBRA-3 | Dimensionar sapatas, com a memória dos recortes do PG.40 (#1428) | 32–44 s | 26–29 s | igual |

Com o PG.40 (contas repetidas cortadas primeiro, a ordem do Eng. Rodrigo) a memória guarda o recorte pelo valor e o
núcleo faz só os recortes diferentes; os dois ganhos se somam.

No recorte 3D da OBRA-7 o `_fora` já não pesa (a triagem das peças de 11/12 tirou o custo); o que sobra lá é a
triangulação (frente de fluidez). Em `marcar_emendas` o resto é `_sobre_um_lado` (numpy por lado), candidato a uma
próxima primitiva.

## Consequências

- Dependência de build nova (Rust + maturin) só para quem gera o instalador; quem roda do código-fonte sem Rust
  continua com o Python.
- Toda mudança numa função de referência precisa da mesma mudança no Rust; o job do CI dispara quando qualquer uma
  delas muda e reprova se divergirem.
- As frentes «Zerar os travamentos do modelador» e «Acelerar ao máximo o processamento» passam a usar estas
  primitivas depois do aceite, seguindo a ordem do Eng. Rodrigo (cortar contas repetidas antes de portar).

## Alternativas

- Numba (BSD-2): mesma velocidade no laço compilado, mas +196 MB no instalador, compilação na primeira chamada e
  cache em disco no programa instalado.
- Cython/C: mesma velocidade, mais código de cola e sem as garantias de memória do Rust.
- Só numpy: bom para contas em vetor, ruim para recortes de tamanho variável.

## Extensão PG.R2: a seção dos pilares (11/12/2026)

O Eng. Rodrigo escolheu (cartão de 11/12/2026, 18h57 UTC, «Sim, começar pelos pilares») portar para o núcleo a
integração da seção, que é ~54 % do tempo dos pilares (método geral: `integracao.esforcos` chamada pelo Newton do
`equilibrio`). Mesmo crate e mesmo módulo (`nucleo/src/secao.rs`, classe `SecaoNucleo`), mesma ponte
(`estructo.geometria.nucleo`) e o Python como reserva e referência.

Regras novas, além das do PG.R1:

1. Somas do numpy: `ndarray.sum` de float64 contíguo = identidade 0,0 + soma par a par do numpy (blocos de 8
   acumuladores até 128 valores, metades múltiplas de 8 acima). Repetida em `soma_par_a_par` e conferida contra o
   numpy em vetores de 0 a 9.000 valores.
2. Potência e hipotenusa: o numpy escolhe a rotina de `v ** 3` conforme o processador (com AVX-512 no Linux usa a SVML,
   que difere da biblioteca C em ~3 % dos valores no último bit). O núcleo chama o PRÓPRIO laço `dd->d` do ufunc
   (`np.power`, `np.hypot`), com o endereço lido da estrutura do ufunc do numpy 2.x pela ponte e conferido contra o
   numpy no primeiro uso; se a conferência falhar, a seção fica no Python. Assim o valor é o do numpy em qualquer
   máquina.
3. Cobertura: diagrama parábola-retângulo com n = 2 (até C50, ELU e 2ª ordem com fluência) e aço bilinear `Aco`.
   Plano uniforme, estádio II, n fracionário (C55–C90) e outra lei de aço ficam no Python.
4. Igualdade: `tests/test_nucleo_secao.py` (5 seções, 2 aços, com e sem desconto, ~900 planos, valor e tipo).
5. PG.R3 (mesmo dia): `resultantes` e `resultantes_varios` do ELU também no núcleo, mesmas regras (soma por plano = soma par a par do bloco; `np.hypot` em vetor pelo laço do numpy).
6. PG.46 (12/12/2026): o laço do Newton do equilíbrio (`equilibrio._newton`) inteiro no núcleo. O sistema 3×3 e a norma
   usam as MESMAS rotinas do numpy: o laço `dd->d` do gufunc `numpy.linalg._umath_linalg.solve1` (dgesv da OpenBLAS do
   numpy) e o `cblas_ddot` dessa OpenBLAS (o que `x.dot(x)` chama; a soma dele depende do processador). A ponte
   (`nucleo.lacos_linalg`) confere as duas contra o numpy em 3.000 casos antes de usar; sem elas, o Newton fica no
   Python. Plano uniforme na busca ou sistema singular (NaN): o núcleo devolve None e o Python refaz a partir do mesmo x.
7. PG.47 (12/12/2026): a curvatura da lei da seção do método geral (`LeiSecao2D._curvatura` com plano inicial) no
   núcleo (`LeiNucleo`): Newton, `_excesso`, `np.linalg.inv` (3×3) e `np.linalg.eigvalsh` (2×2) pelos laços dos gufuncs
   `inv` e `eigvalsh_lo` do numpy, conferidos pela ponte (`nucleo.lacos_lei`). Sistema singular ou NaN: a conta em Python.
8. PG.48 (12/12/2026): os nós da barra do método geral (`_BarraObliqua.estado`) de uma vez no núcleo
   (`LeiNucleo.curvaturas`, com a memória da lei do PG.37 no próprio núcleo); planos dos nós numa matriz (nn, 3).
9. G1c (12/12/2026): a barra do método geral inteira no núcleo (`BarraNucleo`: estado, jacobiano, Newton com busca
   linear e continuação com o sinal do determinante), com os laços do numpy por ponteiro (`matmul`, `solve1` e `det`
   dos gufuncs, `cblas_ddot`, conferidos em `nucleo.lacos_barra`) e a curvatura sem plano inicial
   (`LeiNucleo.curvatura_fria`, partida (1e-4, 0, 0) calculada pelo Python). Nó fora da cobertura: `lei.curvatura` em
   Python chamada pelo núcleo, resposta guardada na memória da lei.
10. G1c, 2ª parte (12/12/2026): a verificação ELU da seção (`elu.aproveitamentos_em_ordem`: limites de N, varredura
    da curva Mx-My com a porta do brentq, direção pelo Newton, aproveitamento) no núcleo (`EluNucleo`, guardado com os
    dados fixos da integração, memória própria das ruínas, dos t e das faixas). `math.remainder` portado do CPython;
    atan2/cos/sin da biblioteca C, como o CPython. Plano uniforme e faixa com extremo ±0 perguntados ao Python; a busca
    de reserva (brentq do SciPy) e os erros do Brent voltam ao Python.
