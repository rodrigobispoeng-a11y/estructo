## 11/12/2026 — IU.F52 malhas do 3D noutra linha (MS.4a)

- Quarta fatia do pedido do Eng. Rodrigo (11/12/2026): modelador sem travamentos nem atrasos, meta de 100 ms por
  comando na OBRA-7 com o 3D aberto. Empilhada no #1443 (MS.2 e MS.3).
- Medido (OBRA-7, vista 3D fora da tela, mover pilar): `cena.aplicar` 0,36 s e `renderer.atualizar` 0,90 s, dos quais
  0,78 s nas malhas dos lotes que mudaram (35 lotes; triangular as lajes recortadas pelo pilar). No desfazer as malhas
  já estão na memória (37 ms).
- `RendererVTK.malhas_em_segundo_plano` (ligado pela `Vista3D` na tela; fora da tela, nos testes e capturas, tudo como
  antes): o lote que já tem ator e cuja malha não está na memória manda `malha_de_prismas` para uma linha própria
  («malhas-3d») e fica com o ator antigo; `colher_malhas` (relógio de 15 ms da vista) monta o que chegou. Lote que
  mudou de novo ou saiu antes de a malha chegar não monta a velha. `desenhar_agora()` de fora, a imagem alta do estilo
  BIM e a imagem da anotação esperam as malhas pendentes.
- As memórias da malha (`malha3d._MALHAS`) e das triangulações guardadas (`triangulacao._GUARDADAS`,
  `_GUARDADAS_TELA`) passaram a ter trava (as duas linhas leem e gravam); `_peca`/`_tampa` já eram `lru_cache`.
- Teste novo `test_malhas_noutra_linha_ms4.py`: a mesma sequência de comandos (inclusive dois comandos antes de a
  malha chegar) dá os mesmos pontos e triângulos por lote que o renderer montando na hora.
- Janela (xvfb, 3D aberto), MS.3 → MS.4a: mover pilar 2551 → 1126 ms, Ctrl+Z 688 → 492, Ctrl+Y 714 → 558, mover viga
  888 → 719, grip 744 → 664, Ctrl+Z grip 558 → 456; prévias 1,97 → 1,78 s (10 movimentos).
- Sobra no mover pilar (perfil): recorte dos encontros no 3D ~0,4 s (marcar_emendas metade), validação das plantas por
  onde o pilar passa ~0,3 s, remoção de itens da planta e textos Romans ~0,3 s, coleta de lixo 0,16 s.
