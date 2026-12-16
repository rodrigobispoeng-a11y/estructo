## 16/12/2026 — RR.35: barras trocadas da flecha refeitas só na rigidez

Frente «Cortar o tempo do processamento global (7)», empilhado no RR.34 (#1746). Perfil da flecha da 06-LAZER depois
do RR.34 (py-spy): `_Rigidez` das barras trocadas ~10 %, `_cargas_locais` dos elementos trocados ~3 %, `_geometria`
(chave pickle) ~2 %, `dataclasses.replace` da barra com o fator novo ~3 %, Mr do Branson refeito por barra ~1 %.

**O que mudou:**
- `nucleo.dados_trocando_rigidez`: o elemento que troca outro na mesma posição, com os mesmos nós, eixo, offsets e
  cargas (a grelha não linear só muda a inércia), usa a geometria e as cargas locais do antigo (as mesmas contas dariam
  as mesmas tuplas e vetores) e refaz só a rigidez (`_Rigidez(..., geometria)`, `_Dados(..., f)`);
- `els_grelha._barra_com_fator`: cópia rasa da barra com os modificadores trocados (o `replace` sem montar o dataclass
  campo a campo; volta ao `replace` se a barra tiver algo além dos campos);
- `fator_branson(..., cache_mr)`: Mr por (seção, sentido, fck, norma), guardado em `_Calculo.fissuracao` e levado
  entre as etapas como o `estadio2`.

**Medidas (nuvem, OBRA-7):** A/B alternado no mesmo container, flechas isoladas: 2ª maior planta 49,1/49,4 →
46,9/46,9 s; 06-LAZER ~67 → 63,9/63,7 s (−5 %), hashes iguais aos do global. No global com as 3 flechas em paralelo o
ganho fica no ruído (14 flechas 256 → 262 s de CPU; global 657 → 698 s numa rodada); vigas e7f4ea3dab8d e docs
44136fa355b3 iguais.

**Prova:** `tests/test_trocas_rr35.py` (dados trocados = feitos do zero, bits de kg, fg, k, kc, f, fc, t, rot; outra
carga refaz tudo; cópia = `replace`), `test_flechas_grelha_nl.py` (Branson com o Mr guardado = sem, `repr` igual),
`test_flechas_remontagem_fl1.py` e `test_montagem_guardada_rr34.py`.

**Fila:** esforços dos elementos (~9 s na LAZER), `_Calculo.novos` (My nas estações, ~5 s), Tᵀ·K·T com ligação
rígida (~2,5 s); SuperLU fica; TÉRREO do hiperestático; RR.9 no notebook.
