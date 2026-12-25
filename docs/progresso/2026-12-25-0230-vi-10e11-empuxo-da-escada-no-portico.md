## 25/12/2026 — VI.10e11: empuxo da escada com patamar solto no pórtico e flecha do L101

- As pontas de fora dos dois lances com um patamar solto levam à grelha e ao pórtico as reações da análise em cascas dos três juntos, com o empuxo (D-3006). Vale em todas as
  repetições e com lances de plantas diferentes: a metade do E5 que sumia (D-3005) volta ao modelo.
- A reação vertical varia na largura da ponta, no lugar de um momento concentrado numa barra; vale também para as escadas em L, em U e helicoidais lançadas inteiras.
- A flecha acima do limite é refeita com a rigidez de cada trecho (D-3007). L101 da OBRA-7: de 3,18 para 2,43 cm, limite 2,51 cm. Nenhuma espessura muda.
- OBRA-7: empuxo de 3,7 a 3,8 tf nas oito escadas em U e 6,45 tf na do L101, soma zero em cada uma. Na grelha, as maiores mudanças (característico): V6 (pé do E2) de 17,6 para
  56,6 kN·m, V244 (topo do E5) de 4,3 para 16,1 kN·m e a laje do tipo junto da escada até 4,6 kN·m a mais por barra.
- A busca dos patamares saiu de `aplicacoes` para `escadas_especiais/com_patamar.py`, para a análise poder usar.
- A revisão independente achou, e foi corrigido com teste: a carga linear ou de trecho de uma rampa no mesmo nível do conjunto sumia da grelha; e, no lance torto ou
  com sobra no apoio, faltava o momento da distância entre a ponta lançada e o fim do eixo calculado (até 7,7 kN·m de desequilíbrio na OBRA-7).
- Testes: `tests/test_escada_com_patamar_portico_vi10e11.py` (corpo livre à mão, empuxo do U à mão, pórtico de barras na flecha).
- Roteiro: `tools/bench/reacoes_escada_patamar.py`.
- Não medido: a armação das vigas e pilares da OBRA-7 no processamento global completo.
