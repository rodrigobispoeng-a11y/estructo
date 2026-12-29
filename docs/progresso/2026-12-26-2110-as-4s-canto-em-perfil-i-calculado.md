## 26/12/2026 — AS.4s: canto da treliça de banzo em perfil I calculado

- Calculadora «Ligação metálica», modelo novo «Canto de treliça, com chapa de topo e chapa de nó»: banzo inclinado, montante ou pilar, chapa de topo, chapa de nó e as
  barras (cantoneira, U ou tubo) na mesma análise. Cada caso tem os seis esforços do banzo e a força de cada barra. D-4063.
- O detalhe em DXF ganha o corte A-A na chapa de topo e o B-B na primeira barra; o memorial e o «Ajustar até passar» também atendem o tipo.
- 3D (macro da chapa de nó): com a diagonal em pé, a chapa agora segue o banzo por 60 mm além da chapa de topo. Antes a solda ali saía com 2 a 30 mm.
- Testes: `test_canto_do_banzo_em_i_as4s.py`, com a geometria por trigonometria, o equilíbrio das reações, o corte nos parafusos e o contorno comparado com o da macro.
- Roteiros: `tools/bench/capturar_as4s.py` (telas, GIF e memorial) e `capturar_detalhe_ligacao.py` com `canto` e `canto_tc`.
- Revisão independente: sem erro de cálculo. Corrigidos: a barra que fica ao trocar de treliça para canto herdava o lado e os furos da que saiu; barra com o nome do banzo e
  nervura na chapa de topo passam a ser recusadas; o teste que desenha todos os tipos passou a montar o canto.
- Pendências: o canto nas «Ligações do projeto» (AS.4t); até lá o aviso «LIGAÇÃO SEM VERIFICAÇÃO» continua no projeto. Comparar com o CYPE Connect.

Validação: aprovado pelo Eng. Rodrigo no cartão em 26/12/2026, 21h46 UTC.
