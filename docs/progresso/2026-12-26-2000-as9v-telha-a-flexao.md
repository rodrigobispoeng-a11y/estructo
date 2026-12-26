## 26/12/2026 — AS.9v Telha à flexão entre as terças e as longarinas

- As telhas trapezoidais e onduladas da cobertura e da parede são verificadas entre os apoios com o peso, a sobrecarga das terças, uma pessoa e o vento do processamento (NBR 14762:2010; D-4130).
- «Perfis de aço» ganha o quadro «Telhas entre os apoios»; quando não atende, diz a espessura ou o vão que resolvem. Na Central, os avisos MET-07 e MET-08.
- As macros das telhas ganham «Carga do catálogo», para a termoacústica e a translúcida; a da parede, «Pontas da telha», para a telha presa no pé ou no alto.
- Mudar a telha ou os apoios refaz a conta sem processar de novo. Projeto processado antes desta versão mostra o quadro depois de processar.
- Testes: `tests/test_flexao_telha_as9v.py`. Capturas e GIF: `tools/bench/capturar_as9v.py`.
- Revisão independente, duas rodadas: entraram o balanço da termoacústica pela carga do catálogo, o conselho só com o que a conta confirma e a longarina que falta num tramo.
- Corrigido na AS.9t e na trava ao giro (AS.9r): o rasgamento da telha em volta do parafuso desconta o zinco, de 5 a 10 % menos resistência.

Pendências: nenhuma.
