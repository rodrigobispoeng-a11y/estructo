## 16/12/2026 — RR.37: fator de Branson em vetores e esforços lidos da pilha

Frente «Cortar o tempo do processamento global (8)». Base: main c888e62 (com o RR.36, #1753).

**Causa:** na flecha da 06-LAZER da OBRA-7 (py-spy, main): `_Calculo.novos` ~10 % (laço por barra: My nos três pontos,
`max(key=abs)`, `fator_branson` em toda barra) e `_esforcos_dos_elementos` ~14 % (16 mil `tuple(b)` por iteração,
mais o dicionário das barras com o giro), quando a iteração só lê Fz e My da ponta i das barras fissuráveis.

**O que mudou:**
- `nucleo.Esforcos`: os esforços do lote ficam na pilha e viram a tupla de antes só quando lidos; `componente` lê uma
  componente de vários elementos direto da pilha. `Resolvido.resultado()` devolve a lista de tuplas de sempre.
- `ResultadoParcial.esforcos` feito na 1.ª leitura; `ponta_i(ids)` dá (Fz, My) com o giro de `_aos_locais` em vetor.
- `_Calculo.novos` em vetores: as parcelas de `_termos_my` somadas uma a uma (mesma ordem), o primeiro de maior
  módulo como o `max`, Mr dos dois sentidos lido uma vez (o mesmo guardado `fissuracao`) e `fator_branson` só nas
  barras com Ma > Mr; as outras ficam com 1,0.
- Momento imposto (AT.2c): a 2.ª passada troca os esforços no lugar, sem virar a lista inteira de tuplas.

**Medidas (nuvem, OBRA-7, flechas gravadas do global, main × ramo no mesmo container):** 14 flechas com os hashes
iguais entre si e ao global; CPU 195,3 → 167,6 s; 06-LAZER 50,5 → 45,9 s (2 rodadas: 53,0/49,4 → 44,5/45,7 s);
2ª maior planta 42,2 → 35,4 s. Global sem pilares 470,0 → 466,7 s (as flechas correm em paralelo); vigas
aaa1cca9219b e docs 44136fa355b3 iguais.

**Prova:** `tests/test_novos_em_vetores_rr37.py` (o laço de antes copiado no teste: fator, Ma e avisos em `repr`, com
barras sem armadura e com face sem aço, três níveis de carga; `ponta_i` com e sem giro e com esforço trocado),
`test_esforcos_em_lote_rr32.py`, `test_flechas_remontagem_fl1.py`, `test_flechas_grelha_nl.py`,
`test_grelha_momento_imposto_at2c.py`, `test_flecha_diferida_tqs_d2241.py`.

**Fila:** o hash do caso em `_preparar` que ninguém lê (~2 % da LAZER); elementos de cada etapa refeitos do zero
(`dados_dos_elementos` ~6 %, `_montar` do snapshot) com a rigidez igual à da etapa anterior; `_Rigidez` das trocadas
(~6 %); SuperLU (~22 %, fica); TÉRREO do hiperestático; RR.9 no notebook.
