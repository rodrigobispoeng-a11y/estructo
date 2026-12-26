## 26/12/2026 — AS.9t Fixadores da telha pela sucção do vento

- Os parafusos das telhas da cobertura e da parede são verificados com o vento do processamento e a sucção local (NBR 14762:2010, 10.5.3; D-4050).
- A macro das telhas ganha o grupo «Parafusos»: quantos por telha em cada apoio, a tração do parafuso e, na termoacústica e na translúcida, a resistência do ensaio.
- «Perfis de aço» ganha o quadro «Fixação das telhas à sucção do vento», com quantos parafusos bastam; a Central, os avisos MET-05 e MET-06. Mudar os parafusos refaz a conta sem processar de novo.
- O detalhe do telhamento desenha e escreve o número de parafusos da macro.
- Revisão independente, duas rodadas: entraram o balanço da telha no beiral e no pé da parede, as bordas dos vãos, a cumeeira com vãos diferentes e o parafuso da onda da junta no corte.
- Corrigido: `metalica_vistas.py` tinha duas `peso_da_chamada` desde a AS.9s, e a prancha de telhamento parava com erro.
- Testes: `tests/test_fixadores_telha_as9t.py`. Capturas e GIF: `tools/bench/capturar_as9t.py`.

Pendências: a calculadora de vento avulsa usar as mesmas funções; telha à flexão entre terças.
