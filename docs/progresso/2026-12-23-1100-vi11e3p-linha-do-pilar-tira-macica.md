## 23/12/2026 — VI.11e3p: linha do pilar entre as nervuras como o TQS (D-2618)

- Onde faltam cubetas (em volta do capitel e junto dos pilares da borda), a linha do pilar é uma tira maciça verificada sozinha. As nervuras
  vizinhas não recebem mais o cortante dela.
- O cortante não é mais interpolado no trecho da linha sem barras.
- Piso 1 do modelo-padrão de geometria: y = 5,648 de 37,0 para 25,8 kN (TQS 25,8); tira x = 5,952 com 75,3 kN (TQS 74,5); estribos
  506 → 313. As outras 17 lajes nervuradas dos modelos-padrão ficam iguais.
- Memória de cálculo com uma linha por tira; planta de cisalhamento com os estribos dela; planta positiva com as barras dela.
- `tools/bench/capturar_plantas_lajes.py` aceita `--geometria`.

Teste: `test_laje_nervurada_tira_do_pilar_d2618.py`. Da D-2613 saiu o teste que prendia a divisão em trecho maciço (a regra antiga da D-503);
a divisão onde há cubetas passou para o teste novo.

Captura: `docs/capturas/VI.11e3p-antes-depois.png`.

Revisão independente: reprovou a primeira versão (negativo de borda indevido na laje contínua, tiras da unidirecional fora do 3D, testes
faltando). Tudo corrigido; a revisão não foi repetida.

Pendências: ver o fim da D-2618.
