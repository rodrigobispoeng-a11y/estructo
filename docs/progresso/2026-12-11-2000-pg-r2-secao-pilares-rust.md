## 11/12/2026 — PG.R2 Seção dos pilares no núcleo Rust (ADR-0017)

Pedido do Eng. Rodrigo (cartão de 11/12/2026, 18h57 UTC, «Sim, começar pelos pilares»): portar para o Rust a
integração da seção, que domina o método geral dos pilares, com o resultado conferido contra o Python.

O que mudou:
- `nucleo/src/secao.rs`: classe `SecaoNucleo` (no mesmo módulo `estructo_nucleo`) com `esforcos(e0, φx, φy)`, a mesma
  conta de `integracao.esforcos` no plano inclinado (Green por trechos + Gauss-Legendre de 8 pontos no concreto,
  barras por aço), operação por operação. Soma = a do numpy (`soma_par_a_par`); `v ** 3` e `np.hypot` pelos laços do
  próprio numpy.
- `estructo/geometria/nucleo.py`: `lacos_numpy()` lê os laços `dd->d` de `np.power` e `np.hypot` e os confere contra o
  numpy antes de usar (falhou = seção no Python).
- `integracao.esforcos`: usa o núcleo quando há (`_secao_nucleo`, guardado com os dados fixos da seção); plano uniforme,
  estádio II, C55–C90 e outra lei de aço ficam no Python. `ESTRUCTO_NUCLEO=python` força a reserva.
- `tests/test_nucleo_secao.py` (igualdade de valor e tipo) no job «núcleo Rust»; ADR-0017 com a seção «Extensão PG.R2».

Medida (nuvem, 1 processo, OBRA-3 P9/P13/P21 pelo pórtico guardado): reserva em Python 708,6 s; núcleo 168,9 s
(4,2×); resultados dos pilares idênticos (sha 268c642a655b nos dois). `esforcos` caiu de ~54 % para ~15 % do tempo.

Próximos candidatos (perfil com o núcleo): Newton do `equilibrio` em volta (~25 %: montagem do resíduo, `linalg.solve`,
norma) e as resultantes do ELU (`resultantes_varios`/`_direcao_por_newton`, ~17 %), ambos portáveis igual bit a bit
exceto o `linalg.solve`/`norm` do OpenBLAS, que precisariam do mesmo cuidado dos laços do numpy.
