## 28/11/2026 — U.15k (M.4c) Corrida, viga alavanca e bloco flexível no memorial

- `fundacoes/sapatas/memoria_sapata.py`:
  - `memoria_da_corrida`: dados, solo (NBR 6122:2022, 7.6.2; σmín só com momento transversal), rigidez (22.6.1),
    flexão na seção S1 do CEB-70 (As,ef × máx(As,calc; ρmín·h)), cortante (19.5.3.1 rígida, 19.4.1 flexível) e
    distribuição (Tabela 19.1), por metro de parede, em tf; as falhas sem passo próprio (largura mínima) viram aviso.
    `CorridaProcessada` guarda os `dados` do cálculo.
  - `memoria_da_alavanca`: dados, e1 e R1 (Bastos, 2019, eq. 1.77) e as verificações do motor do SapataCalc em três
    seções (geometria e cargas, viga alavanca, sapata de divisa), com o texto em tf e vírgula decimal.
  - `texto_do_motor`: número seguido de unidade («(6.03 cm²)») é medida, não item de norma.
  - `memorias_do_processamento` junta isoladas, corridas e alavancas na ordem natural dos nomes.
- `motor_alavanca`: o Ø do arranque do P1 (U.15j) vai ao motor; sem ele, «Arranque do P1 na viga» fica pendente.
- `fundacoes/blocos/memoria_bloco.py`: seção «Modelo sólido do bloco flexível (D-211)» (malhas × As da envoltória,
  cortante na faixa b2, punção, cortante local, ancoragem sólido × treliça); a treliça e os nós viram comparação
  (o que não atende ali vira RESSALVA), como a Central rebaixa BLO-04/05/06 no flexível (D-650).
- `aplicacoes/memorias.py`: o filtro por nome aceita «Sapata corrida SC1» e «Viga alavanca VA1».
- Testes: `test_memorial_m4c_corrida.py` (3, oráculo de `test_sapata_corrida.py`), `test_memorial_m4c_alavanca.py`
  (4, e1 e R1 à mão), `test_memorial_m4c_bloco_flexivel.py` (3).
- Capturas: `/mnt/project-files/estructo/memorial/m4c/`.
- Pendência: a sapata do equilíbrio da alavanca não tem memória própria (o motor dá só a armadura dela).
