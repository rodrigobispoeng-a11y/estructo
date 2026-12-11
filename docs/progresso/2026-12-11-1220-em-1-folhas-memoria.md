## 11/12/2026 — EM.1: caixas dos documentos e relação do aço contadas uma vez por operação

- Pedido do Eng. Rodrigo (11/12, 14h46 UTC): «Continue verificando oportunidades de otimização». Frente nova EM
  (`docs/roadmap/32-em.md`), a partir do E1/E2/E8 do ranking de desempenho.
- `desenho/folha.py`: `memoria()` (contexto aninhável, por linha de execução) guarda `caixa_ocupada`, a origem da vista
  e a caixa da relação do aço; as funções de leitura (`conflitos_da_posicao`, `conflitos_da_folha`,
  `vistas_em_conflito`, `problemas_da_folha`, `vistas_impressas`, `propriedades_da_folha`, `relacao_prancha.desenho`)
  rodam dentro dela; a tela também (`redesenhar` da folha, avisos, painel Propriedades, `redesenhar_folhas`). A chave
  é a identidade do documento, da lista de objetos e de níveis e a escala; a relação, também as vistas da folha.
  `comandos.aplicar` chama `folha.esquecer()`. Fora da memória, tudo como antes.
- Medida (OBRA-7, sem perfil, janela real): abrir folha de pilares 4,22 → 1,45 s; vigas 3,21 → 1,08 s; fôrmas
  10,4 → 7,5 s; redesenhar as 6 folhas abertas 2,99 → 0,28 s; emitir vigas 1,90 → 1,31 s. DXF das 6 folhas emitidas
  iguais à main (fora data, GUID e ordem da seção CLASSES).
- Teste: `tests/test_folha_memoria_e1.py` (mesmos resultados com e sem memória; mudança no meio não usa o guardado).
- Pendências: EM.2–EM.6 na frente.
